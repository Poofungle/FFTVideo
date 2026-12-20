import gc
import math
import os
import subprocess
import tempfile
import time
from time import process_time
#hevc_nvenc vs h264_nvenc

#Annoyingly it seems there is a problem with 10bit videos, or maybe HDR. More testing is needed. (Decoding went from 1 second to more than 60)
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
import numpy as np
import torch
from torchcodec.decoders import VideoDecoder, set_cuda_backend, AudioDecoder
from torchcodec.encoders import VideoEncoder, AudioEncoder
import shutil

ffmpeg = shutil.which("ffmpeg")
ffprobe = shutil.which("ffprobe")

if not ffmpeg or not ffprobe:
    raise RuntimeError("FFmpeg or FFprobe not found on PATH. Ensure Gyan.FFmpeg.Shared is installed.")

print("FFmpeg:", ffmpeg)

def stacktofile(encoded_tensors, out_path, audio,chunk=16, device="cuda", fps=None,slicedim=2):
    decoders = [VideoDecoder(t, device=device) for t in encoded_tensors]

    n_frames = min(len(d) for d in decoders)
    if slicedim == 2:
        W = decoders[0].metadata.width
        H = sum(d.metadata.height for d in decoders)
    elif slicedim == 3:
        W = sum(d.metadata.width for d in decoders)
        H = decoders[0].metadata.height
    elif slicedim == 0:
        H = decoders[0].metadata.height
        W = decoders[0].metadata.width
    if fps is None:
        fps = decoders[0].metadata.average_fps
    #if len(decoders) == 1:
    #    with open(out_path, "wb") as f:
    #        f.write(encoded_tensors[0].cpu().numpy().tobytes())
    #    return
    cmd = [
        ffmpeg, "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(fps),
        "-i", "pipe:0",
        "-i", audio[0],
        "-map", "0:v",
        "-map", "1:a",
        "-c:a", "aac", "-b:a", "192k",
        "-threads", "4",
        #"-crf", "0",
        "-c:v", "hevc_nvenc", "-preset", "p7",
        "-pix_fmt", "yuv420p",
        "-rc", "vbr", "-cq", "19", "-b:v", "0",#This CQ should become an arg later but that's not priority yet
        "-movflags", "+faststart",
        out_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    try:
        if slicedim == 0:
            for d in decoders:
                for start in range(0, len(d), chunk):
                    stop = min(start + chunk, len(d))
                    frames = d.get_frames_in_range(start, stop).data
                    proc.stdin.write(frames.permute(0, 2, 3, 1).cpu().contiguous().numpy())
                    del frames
        else:
            for start in range(0, n_frames, chunk):
                stop = min(start + chunk, n_frames)
                parts = [d.get_frames_in_range(start, stop).data for d in decoders]
                stacked = torch.cat(parts, dim=slicedim)
                frames = stacked.permute(0, 2, 3, 1).cpu().contiguous()
                proc.stdin.write(frames.numpy())
                del parts, stacked, frames
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg failed")
    except BaseException:
        proc.kill()
        os.remove(audio[0])
        raise
    os.remove(audio[0])







@torch.inference_mode()
@set_cuda_backend("ffmpeg")
def applyFTT(input_path, output_path, runStringV,runStringA,customNodes, expectedMul=1,gpu_fraction=0.8, gpu_prop_for_stor=0.65, extrarowspace = 3,
             decode_chunk=32, inter_qp=14,slicedim=2,allowShapeChange=True):
    if slicedim==1:
        raise RuntimeError("Sorry can not slice on dim 1")
    compiledV = compile(runStringV, "<node_graph>", "exec")
    compiledA = compile(runStringA, "<node_graph>", "exec")
    functionScope = {
        "torch": torch
    }
    compiledFunctions = compile(customNodes, "<node_functions>", "exec")
    exec(compiledFunctions, functionScope, functionScope)

    DEVICE = torch.device("cuda")
    print("Opening video...")
    decoder = VideoDecoder(input_path,device=DEVICE)
    frame_count = len(decoder)
    print("Metadata:", decoder.metadata)
    fps = decoder.metadata.average_fps
    print(f"Frame Rate: {fps}")
    first_frame = decoder.get_frame_at(0).data

    if first_frame.ndim != 3:
        raise RuntimeError(
            f"Unexpected frame shape: "
            f"{first_frame.shape}"
        )

    channels, video_height, video_width = (
        first_frame.shape
    )


    print(
        "Resolution:",
        f"{video_width}x{video_height}"
    )

    print(
        "Channels:",
        channels
    )

    print("Finding GPU tile size...")

    dimss= [frame_count,channels,video_height,video_width]
    usedDim = dimss[slicedim]
    free_gpu_memory, _ = torch.cuda.mem_get_info()
    budget = free_gpu_memory * gpu_fraction
    dimss.pop(slicedim)
    row_bytes=1
    for dim in dimss:
        row_bytes*=dim
    #row_bytes = channels * video_width * frame_count

    dimss= [frame_count,channels,video_height,video_width]
    if not allowShapeChange:
        expectedMul=-1
    rowsinstrip = int((budget * gpu_prop_for_stor) // (row_bytes*(1+(1+expectedMul))))
    print(f"Rows in strip preferred: {rowsinstrip}")
    if not allowShapeChange:
        expectedMul=0
    rowsincompute = int((budget * (1-gpu_prop_for_stor)) // (row_bytes*4*(1+extrarowspace)*(1+expectedMul)))
    if rowsinstrip < 2 or rowsincompute < 1:
        raise RuntimeError("Not enough GPU memory for a single row across all frames")
    rowsinstrip = max(50, rowsinstrip)
    numstrips = math.ceil(usedDim / min(rowsinstrip, usedDim))
    rowsinstrip = math.ceil(usedDim / numstrips)
    rowsinstrip += rowsinstrip & 1
    rowsincompute = min(rowsincompute, rowsinstrip)
    #rowsinstrip = 0
    if rowsinstrip<50:
        rowsinstrip = 50
        rowsincompute = int(min(50,max(1,(budget - rowsinstrip*row_bytes)/(row_bytes*4*(1+extrarowspace)))))
        numstrips = math.ceil(usedDim / min(rowsinstrip, usedDim))

    print(f'Doing {numstrips} strips, {rowsinstrip} rows per strip, {rowsincompute} rows per compute block')


    a=time.time()
    az=time.time()
    src = torch.from_numpy(np.fromfile(input_path, dtype=np.uint8))
    encoded_tensors=[]
    print("Starting processing...")

    for i in range(numstrips):
        b = time.time()
        h1 = rowsinstrip*i
        h2 = min(usedDim,rowsinstrip*(i+1))
        s = [slice(None)] * 4
        s[slicedim] = slice(h1, h2)
        rows = h2 - h1
        if rows <= 0:
            print("Ran out of rows")
            break
        farg = frame_count
        carg = channels
        harg = video_height
        warg = video_width
        if slicedim ==0:
            farg = rows
        elif slicedim == 1:
            carg = rows
        elif slicedim == 2:
            harg = rows
        elif slicedim == 3:
            warg = rows

        newvid = False
        decoder = VideoDecoder(src, device="cuda")
        if slicedim == 0:
            video = decoder.get_frames_in_range(h1, h2).data
            del decoder
        else:
            video = torch.zeros((farg, carg, max(50, harg), max(50, warg)), dtype=torch.uint8, device=DEVICE)
            for start in range(0, frame_count, decode_chunk):
                stop = min(start + decode_chunk, farg)
                frames = decoder.get_frames_in_range(start, stop).data
                video[start:stop, :, :harg, :warg] = frames[tuple(s)]
                del frames
            del decoder
        torch.cuda.synchronize()
        print(f"Decoding {time.time() - b}")
        b = time.time()
        for r0 in range(0,rows,rowsincompute):
            r1 = min(r0+rowsincompute,rows)
            ps = [slice(None)] * 4
            ps[slicedim] = slice(r0, r1)
            scope = {
                "video": video[tuple(ps)].float()
            }
            exec(compiledV, functionScope, scope)

            out = scope["video"]
            del scope
            out=out.clamp_(0, 255).round_().to(torch.uint8)
            #print(out.shape)
            if allowShapeChange:
                if not torch.is_tensor(newvid):
                    newvid = out
                else:
                    newvid = torch.cat([newvid,out],slicedim)
            else:
                video[tuple(ps)] = out
                newvid = video[:, :, :harg, :warg]
            del out
        del video
        torch.cuda.synchronize()
        print(f"Processing {time.time() - b}")
        b = time.time()
        T, C, H, W = newvid.shape
        encoder = VideoEncoder(
            newvid,
            frame_rate=fps,
        )

        b = time.time()

        encoded_tensors.append(encoder.to_tensor(
            format="mp4",
            codec="hevc_nvenc",
            preset="p4",
            extra_options={"rc": 0, "qp": inter_qp},
        ))
        del encoder, newvid
        torch.cuda.synchronize()
        print(f"Encoding {time.time() - b}")
        b = time.time()
        print(sum(t.untyped_storage().nbytes() for t in encoded_tensors) / 2 ** 20, "MiB held",i)

    torch.cuda.synchronize()
    print(az-time.time())

    print("Processing Audio...")
    decoder = AudioDecoder(input_path)
    audio = decoder.get_all_samples()
    sr = audio.sample_rate
    audio=audio.data.to(DEVICE)
    if audio.dim()>1:
        audio=audio.movedim(1,0)

    scope = {
        "audio": audio
    }
    exec(compiledA, functionScope, scope)
    audio = scope["audio"]
    if audio.dim()>1:
        audio=audio.movedim(1,0)
    del scope
    audio = audio.to("cpu")
    with tempfile.NamedTemporaryFile(suffix=".flac", delete=False) as f:
        audio_path = f.name
        AudioEncoder(audio, sample_rate=sr).to_file(f.name)
        print(audio_path)

    audio = (audio_path, sr)
    print("Writing to file...")
    gc.collect()
    torch.cuda.empty_cache()
    stacktofile(encoded_tensors, output_path,audio,slicedim=slicedim,chunk=decode_chunk)
    torch.cuda.synchronize()
    print(az-time.time())
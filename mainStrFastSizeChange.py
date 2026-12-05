import math
import os
import subprocess
import tempfile
import time
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
import numpy as np
import torch
from torchcodec.decoders import VideoDecoder, set_cuda_backend, AudioDecoder
from torchcodec.encoders import VideoEncoder, AudioEncoder
import static_ffmpeg

ffmpeg, ffprobe = static_ffmpeg.run.get_or_fetch_platform_executables_else_raise()
print("FFmpeg:", ffmpeg)

def stacktofile(encoded_tensors, out_path, audio,chunk=16, device="cuda", fps=None):
    decoders = [VideoDecoder(t, device=device) for t in encoded_tensors]

    n_frames = min(len(d) for d in decoders)
    W = decoders[0].metadata.width
    H = sum(d.metadata.height for d in decoders)
    if fps is None:
        fps = decoders[0].metadata.average_fps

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
        "-c:v", "h264_nvenc", "-preset", "p7",
        "-pix_fmt", "yuv420p",
        "-rc", "vbr", "-cq", "19", "-b:v", "0",#This CQ should become an arg later but that's not priority yet
        "-movflags", "+faststart",
        out_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    try:
        for start in range(0, n_frames, chunk):
            stop = min(start + chunk, n_frames)
            parts = [d.get_frames_in_range(start, stop).data for d in decoders]
            stacked = torch.cat(parts, dim=2) #Possibly make this an arg
            frames = stacked.permute(0, 2, 3, 1).cpu()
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
def applyFTT(input_path, output_path, runStringV,runStringA, expectedMul=1,gpu_fraction=0.8, gpu_prop_for_stor=0.65, extrarowspace = 3,
             decode_chunk=32, inter_qp=14):
    compiledV = compile(runStringV, "<node_graph>", "exec")
    compiledA = compile(runStringA, "<node_graph>", "exec")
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

    free_gpu_memory, _ = torch.cuda.mem_get_info()
    budget = free_gpu_memory * gpu_fraction
    row_bytes = channels * video_width * frame_count
    rowsinstrip = int((budget * gpu_prop_for_stor) // (row_bytes*(1+(1+expectedMul))))
    print(f"Rows in strip preferred: {rowsinstrip}")
    rowsincompute = int((budget * (1-gpu_prop_for_stor)) // (row_bytes*4*(1+extrarowspace+expectedMul)))
    if rowsinstrip < 2 or rowsincompute < 1:
        raise RuntimeError("Not enough GPU memory for a single row across all frames")
    rowsinstrip = max(50, rowsinstrip)
    numstrips = math.ceil(video_height / min(rowsinstrip, video_height))
    rowsinstrip = math.ceil(video_height / numstrips)
    rowsinstrip += rowsinstrip & 1
    rowsincompute = min(rowsincompute, rowsinstrip)
    #rowsinstrip = 0
    if rowsinstrip<50:
        rowsinstrip = 50
        rowsincompute = int(min(50,max(1,(budget - rowsinstrip*row_bytes)/(row_bytes*4*(1+extrarowspace)))))
        numstrips = math.ceil(video_height / min(rowsinstrip, video_height))

    print(f'Doing {numstrips} strips, {rowsinstrip} rows per strip, {rowsincompute} rows per compute block')


    a=time.time()
    az=time.time()
    src = torch.from_numpy(np.fromfile(input_path, dtype=np.uint8))
    encoded_tensors=[]
    print("Starting processing...")

    for i in range(numstrips):
        b = time.time()
        h1 = rowsinstrip*i
        h2 = min(video_height,rowsinstrip*(i+1))
        rows = h2 - h1
        if rows <= 0:
            print("Ran out of rows")
            break
        video = torch.zeros((frame_count, channels, max(50,rows),max(50,video_width)), dtype=torch.uint8, device=DEVICE)
        newvid = False
        decoder = VideoDecoder(src, device="cuda")
        for start in range(0, frame_count, decode_chunk):
            stop = min(start + decode_chunk, frame_count)
            frames = decoder.get_frames_in_range(start, stop).data
            video[start:stop, :, :rows, :video_width] = frames[:, :, h1:h2, :]
            del frames
        del decoder
        torch.cuda.synchronize()
        print(f"Decoding {time.time() - b}")
        b = time.time()
        for r0 in range(0,rows,rowsincompute):
            r1 = min(r0+rowsincompute,rows)
            scope = {
                "torch": torch,
                "video": video[:, :, r0:r1, :video_width].float()
            }
            exec(compiledV, scope, scope)
            out = scope["video"]
            del scope
            out=out.clamp_(0, 255).round_().to(torch.uint8)
            #print(out.shape)
            if not torch.is_tensor(newvid):
                newvid = out
            else:
                newvid = torch.cat([newvid,out],2)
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
            codec="h264_nvenc",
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
        "torch": torch,
        "audio": audio
    }
    exec(compiledA, scope, scope)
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
    stacktofile(encoded_tensors, output_path,audio)
    torch.cuda.synchronize()
    print(az-time.time())
if __name__ == '__main__':
    strn='''v2_var_ =0
v8_var_ =255
v10_var_ =torch.ops.aten.size.int(self= video, dim= v2_var_, )
v9_var_ =torch.ops.aten.fmod.Scalar(self= torch.ops.aten.fft_irfft(self= torch.ops.aten.abs(self= torch.ops.aten.fft_rfft(self= video, n= v10_var_, dim= v2_var_, ), ), n= v10_var_, dim= v2_var_, ), other= v8_var_, )
del v10_var_
video=v9_var_
del v9_var_'''
    applyFTT("input.mp4", "test.mp4", strn,"audio=audio")
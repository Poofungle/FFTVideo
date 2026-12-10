import gc
import json
import math
import sys
import threading
import traceback
from multiprocessing import Process

import dearpygui.dearpygui as dpg
import torch
import importlib
from operator import attrgetter
from pathlib import Path

import GUIConsole
from NodeCompile.GraphStuff import *
from main import applyFTT


#This may need a full rewrite...
#That would make the next one a rewrite of a rewrite of a rewrite...
#                                       (GUI and speed)  (From java->python)


if __name__ == '__main__':
    SAVE_DIR = Path("saves")
    SAVE_DIR.mkdir(exist_ok=True)
    CUSTOMS_DIR = Path("customs")
    CUSTOMS_DIR.mkdir(exist_ok=True)
    EDITOR = "NodeEditor"
    CUSTOM_PRE = "user::"

    def get_object_from_path(dotted_path: str):
      parts = dotted_path.split(".")
      obj = importlib.import_module(parts[0])
      if len(parts) > 1:
        obj = attrgetter(".".join(parts[1:]))(obj)
      return obj

    def getDoc(path):
        func = get_object_from_path(path)
        return getattr(func, "__doc__", None)

    with open('atens.json', 'r') as file:
        funcs = json.load(file)



    dpg.create_context()
    dpg.create_viewport(title= "Test")
    dpg.setup_dearpygui()



#Possible future goals: live type enforcing, bug prevention
def link_cb(sender, app_data):
    input_pin = app_data[1]
    links = dpg.get_item_children(sender, slot=0) or []

    for link in links:
        cfg = dpg.get_item_configuration(link)
        if cfg["attr_1"] == input_pin or cfg["attr_2"] == input_pin:
            if not(dpg.get_item_label(dpg.get_item_parent(app_data[0])) in ["Audio Start", "Video Start"]):
                dpg.delete_item(link)

    dpg.add_node_link(app_data[0], app_data[1], parent=sender)

def delink_cb(sender, app_data):
    dpg.delete_item(app_data)


def inLinePython():
    with dpg.child_window(resizable_x=True,resizable_y=True,width=100,height=30):
        dpg.add_input_text(
            multiline=True,
            width=-1,
            height=-1,
            tab_input=True
        )

def add_list_input(sender, app_data):
    btn_attr = dpg.get_item_parent(sender)
    node = dpg.get_item_parent(btn_attr)
    with dpg.node_attribute(parent=node, before=btn_attr, attribute_type=dpg.mvNode_Attr_Input):
        list_input()

def remove_list_input(attr_id):
    for link in dpg.get_item_children(EDITOR, slot=0) or []:
        cfg = dpg.get_item_configuration(link)
        if cfg["attr_1"] == attr_id or cfg["attr_2"] == attr_id:
            dpg.delete_item(link)
    dpg.delete_item(attr_id)

def list_input(amount = 1):
    with dpg.group(horizontal=True) as b:
        inputt = dpg.get_item_parent(b)
        dpg.add_text("element")
        dpg.add_button(label="D", callback=lambda: remove_list_input(inputt))
    #Very hacky, but it works. If I were to do a rewrite I would make this stuff more flexible
    if amount==0:
        dpg.delete_item(dpg.get_item_parent(b))
    for _ in range(amount-1):
        add_list_input(b,0)

def delNode(node):
    attrs = set(dpg.get_item_children(node, 1))
    for link in dpg.get_item_children(EDITOR, 0):
        cfg = dpg.get_item_configuration(link)
        if cfg["attr_1"] in attrs or cfg["attr_2"] in attrs:
            dpg.delete_item(link)
    dpg.delete_item(node)

if __name__ == '__main__':

    SIMPLE_NODES = {
        "Number":      [(dpg.mvNode_Attr_Output, lambda: dpg.add_input_double(width=80))],
        "Any":      [(dpg.mvNode_Attr_Output, lambda: dpg.add_input_text(width=80,hint="[0,1,2]"))],
        "List":      [(dpg.mvNode_Attr_Input, list_input),(dpg.mvNode_Attr_Static,lambda: dpg.add_button(label="+ Add item", callback=add_list_input)),(dpg.mvNode_Attr_Output, lambda: dpg.add_text("list"))],
        "Argument":      [(dpg.mvNode_Attr_Output, lambda: dpg.add_input_text(width=80,hint="Name for your argument"))],
        "Output":      [(dpg.mvNode_Attr_Input, lambda: dpg.add_text("Output"))],
        "Comment":      [(dpg.mvNode_Attr_Static, inLinePython)],
        "Python":      [(dpg.mvNode_Attr_Output, inLinePython)],
        "Integer":     [(dpg.mvNode_Attr_Output, lambda: dpg.add_input_int(width=80))],
        "Video Start": [(dpg.mvNode_Attr_Output, lambda: dpg.add_text("Video"))],
        "Video End":   [(dpg.mvNode_Attr_Input,  lambda: dpg.add_text("Video"))],
        "Audio Start": [(dpg.mvNode_Attr_Output, lambda: dpg.add_text("Audio"))],
        "Audio End":   [(dpg.mvNode_Attr_Input,  lambda: dpg.add_text("Audio"))],
    }

def create_node(kind, pos,v=1):
    with dpg.node(label=kind, parent=EDITOR, pos=pos) as node:
        if CUSTOM_PRE in kind:
            with open(CUSTOMS_DIR / f"{kind.split(CUSTOM_PRE)[1]}.json") as f:
                data = json.load(f)
                for nodeEntry in data["nodes"]:
                    type = nodeEntry["kind"]
                    if type == "Argument":
                        with dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Input,shape=dpg.mvNode_PinShape_CircleFilled):
                            dpg.add_text(nodeEntry["value"])
                with dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Output):
                    dpg.add_text("output")
                with dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Static):
                    dpg.add_button(label="Explode",callback=lambda: (drop_cb(0,"(LoadNSave)"+kind.split(CUSTOM_PRE)[1],0),delNode(node)))
        elif kind in SIMPLE_NODES:
            if kind in ("List", "Tuple"):
                widgets = SIMPLE_NODES[kind]
                attType, widget = widgets[0]
                with dpg.node_attribute(attribute_type=attType):
                    widget(v)
                for attType, widget in widgets[1:]:
                    with dpg.node_attribute(attribute_type=attType):
                        widget()
            else:
                widgets = SIMPLE_NODES[kind]
                for attType, widget in widgets:
                    with dpg.node_attribute(attribute_type=attType):
                        widget()
        else:
            funcn = kind
            for i, arg in enumerate(funcs[funcn]["args"]):
                if arg["required"]:
                    with dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Input, shape=dpg.mvNode_PinShape_CircleFilled):
                        dpg.add_text(arg["name"])
                else:
                    with dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Input, shape=dpg.mvNode_PinShape_Circle):
                        dpg.add_text(arg["name"])
            with dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Output):
                dpg.add_text(f"-> {funcs[funcn]["returns"][0]}")
    return node


def parse(nodes,links):
    attlookup = {}  # att ID -> (att index, node index)
    saved_nodes = []
    for nodeindex, node in enumerate(nodes):
        atts = dpg.get_item_children(node, 1)
        for attindex, att in enumerate(atts):
            attlookup[att] = (nodeindex, attindex)
        kind = dpg.get_item_label(node)
        saved_node = {"kind": kind, "pos": dpg.get_item_pos(node)}
        if kind in ("Number", "Integer","Any","Argument"):
            widget = dpg.get_item_children(atts[0], 1)[0]
            saved_node["value"] = dpg.get_value(widget)
        if kind in ("Python", "Comment"):
            widget = dpg.get_item_children(dpg.get_item_children(atts[0], 1)[0],1)[0]
            saved_node["value"] = dpg.get_value(widget)
        if kind in ("Tuple", "List"):
            saved_node["value"] = len(atts)-2
        #if kind in ("Argument", "Output"):
        #    raise ValueError("You can not run a function definition")

        saved_nodes.append(saved_node)
    saved_links = []
    for linkindex, link in enumerate(links):
        cfg = dpg.get_item_configuration(link)
        a1, a2 = cfg["attr_1"], cfg["attr_2"]
        if a1 in attlookup and a2 in attlookup:  # Don't include broken nodes
            saved_links.append([attlookup[a1], attlookup[a2]])  # (Node index, attributes index) -> other end
    return saved_nodes, saved_links


def genCustNode(pnodes,plinks,output,name):
    nodeObjs, _, _, _, _, _, _, _, _ = collectNodes(pnodes, plinks, False)
    importantNodes = getImportantNodes([nodeObjs[output]], nodeObjs)
    args = []
    for node in importantNodes:
        if node.kind == "Argument":
            args.append(node.outputs[0].value)
    # print([nodeObjs[a.node] for a in nodeObjs[VideoEnd].getInNodes()])
    SafeNode = orderNodes(importantNodes, nodeObjs)
    # Could likely just use negative number but ill worry about that later
    runstr, relieson = selPath(importantNodes, pnodes, SafeNode, math.inf, math.inf, math.inf, math.inf, nodeObjs, "___")
    funcdef = "def customNode" + name + "(" + ", ".join(str(arg) for arg in args) + "):"
    for line in runstr.split("\n"):
        funcdef += "\n\t" + line
    #print(funcdef)
    print(relieson)
    return funcdef, args, relieson



def save_selected(sender, app_data, user_data):
    name = dpg.get_value("SaveName")
    nodes = dpg.get_selected_nodes(EDITOR)
    links = dpg.get_selected_links(EDITOR)
    if not name or not nodes:
        return
    saved_nodes, saved_links = parse(nodes, links)
    #print(saved_nodes,saved_links)
    outs = 0
    output = 0
    args=[]
    for n,saved_node in enumerate(saved_nodes):
        if saved_node["kind"] == "Output":
            outs+=1
            output = n
        if saved_node["kind"] == "Argument":
            args.append(saved_node["value"])

    if outs == 1:
        #print(output)
        with dpg.window(label="???", width=600, height=400,on_close=lambda s: dpg.delete_item(s)) as win:
            dpg.add_text("Would you like to save as a custom node?")
            with dpg.group(horizontal=True):
                dpg.add_button(
                    label="Yes",
                    callback=lambda: (save(name, saved_nodes, saved_links, CUSTOMS_DIR,args),
                                      dpg.delete_item(win))
                )
                dpg.add_button(
                    label="No",
                    callback=lambda: (save(name, saved_nodes, saved_links, SAVE_DIR),
                                      dpg.delete_item(win))
                )
    else:
        save(name, saved_nodes, saved_links, SAVE_DIR)
        #with open(SAVE_DIR / f"{name}.json", "w") as f:
        #    json.dump({"nodes":saved_nodes,"links":saved_links}, f)
def save(name,saved_nodes,saved_links,SAVE_DIRs,args = None):
    with open(SAVE_DIRs / f"{name}.json", "w") as f:
        if args:
            json.dump({"nodes": saved_nodes, "links": saved_links,"args":args}, f)
        else:
            json.dump({"nodes": saved_nodes, "links": saved_links}, f)
        refresh_saved()
def load_saved(file, pos,custom=False):
    if custom:
        with open(CUSTOMS_DIR / f"{file}.json") as f:
            data = json.load(f)
    else:
        with open(SAVE_DIR / f"{file}.json") as f:
            data = json.load(f)
    min_x = min(n["pos"][0] for n in data["nodes"])
    min_y = min(n["pos"][1] for n in data["nodes"])
    nodes = []
    for nodeEntry in data["nodes"]:
        nodePos = (nodeEntry["pos"][0]-min_x+pos[0], nodeEntry["pos"][1]-min_y+pos[1])
        kind = nodeEntry["kind"]
        node=create_node(kind, nodePos,nodeEntry.get("value",1))
        if kind in ("Number", "Integer", "Any","Argument") and "value" in nodeEntry:
            att = dpg.get_item_children(node,1)[0]
            dpg.set_value(dpg.get_item_children(att, 1)[0],nodeEntry["value"])
        if kind in ("Python","Comment"):
            att = dpg.get_item_children(dpg.get_item_children(node, 1)[0],1)[0]
            if "value" in nodeEntry:
                dpg.set_value(dpg.get_item_children(att, 1)[0], nodeEntry["value"])
        nodes.append(node)
    for linkEntry in data["links"]:
        attA = dpg.get_item_children(nodes[linkEntry[0][0]], 1)[linkEntry[0][1]]
        attB = dpg.get_item_children(nodes[linkEntry[1][0]], 1)[linkEntry[1][1]]
        dpg.add_node_link(attA,attB,parent=EDITOR)

#Works well, however the "fallback" is the first one triggered, a more robust option would be good.
def drop_cb(sender, app_data, user_data):
    mx, my = dpg.get_mouse_pos(local=False)
    ex, ey = dpg.get_item_rect_min(EDITOR)
    for node in dpg.get_item_children(EDITOR, 1) or []:
        sx, sy = dpg.get_item_rect_min(node)
        gx, gy = dpg.get_item_pos(node)
        if sx or sy:
            ex, ey = sx - gx, sy - gy
            break
    pos = [mx - ex, my - ey]
    if app_data.startswith("(LoadSave)"):
        load_saved(app_data.split("(LoadSave)")[1], pos)
    elif app_data.startswith("(LoadNSave)"):
        load_saved(app_data.split("(LoadNSave)")[1], pos,True)
    elif app_data.startswith("(LoadNode)"):
        create_node(CUSTOM_PRE+app_data.split("(LoadNode)")[1], pos)
    else:
        create_node(app_data,pos)

def delSav(sender, app_data, user_data):
    Path(user_data).unlink()
    refresh_saved()
def refresh_saved():
    dpg.delete_item("SavedList", children_only=True)
    for f in sorted(SAVE_DIR.glob("*.json")):
        with dpg.group(parent="SavedList",horizontal=True):
            t = dpg.add_text(f.stem, color=(127, 255, 127))
            b=dpg.add_button(label="D", callback=delSav, user_data=f)
            with dpg.tooltip(parent=b):
                dpg.add_text("delete")
            with dpg.drag_payload(parent=t, drag_data="(LoadSave)" + f.stem, payload_type="item"):
                dpg.add_text(f.stem, color=(127, 255, 127))
    for f in sorted(CUSTOMS_DIR.glob("*.json")):
        with dpg.group(parent="SavedList",horizontal=True):
            t = dpg.add_text(f.stem, color=(0, 127, 255))
            b=dpg.add_button(label="D", callback=delSav, user_data=f)
            with dpg.tooltip(parent=b):
                dpg.add_text("delete")
            with dpg.drag_payload(parent=t, drag_data="(LoadNode)" + f.stem, payload_type="item"):
                dpg.add_text(f.stem, color=(0, 127, 255))

def callback(sender, app_data, user_data):
    dpg.set_value(user_data, app_data)

def opentextbox(sender, app_data, user_data):
    with dpg.window(label="Doc String",width=600,height=400,on_close=lambda s: dpg.delete_item(s)):
        dpg.add_text(getDoc(user_data.split(".")[0].replace("fft_","fft.").replace("linalg_","linalg.").replace("special_","special.").replace("aten::","torch.")),wrap=0)

def genStatement(node,VideoStart,AudioStart,pathrem):
    curString=""
    b = ["(",")"]
    eq="= "
    if CUSTOM_PRE in node.kind:
        op = "customNode"+node.kind.replace(CUSTOM_PRE, "").replace(" ","_")
    elif node.kind in ("List","Tuple"):
        op = ""
        eq=""
        if node.kind == "List":
            b=["[","]"]
    else:
        op = "torch.ops." + node.kind.replace("::", ".")
    curString += op + b[0]
    for iN in node.inNodes:
        for line in iN.lines:
            #print(line)
            #print(line.argout.node)
            val = "video" if line.argout.node == VideoStart else "audio" if line.argout.node == AudioStart else "v" + str(
                line.argout.node)
            if not val == pathrem:
                if val == "video" or val == "audio":
                    curString += line.argin.name + eq + val + ", "
                else:
                    curString += line.argin.name + eq + val + "_var_, "
    curString += b[1]+"\n"
    return curString

def selPath(importantNodes,pnodes,SafeNode,VideoEnd,AudioEnd,VideoStart,AudioStart,nodeObjs,pathrem):
    curString=""
    nodeCounter: dict[Node, int] = {}
    funcDefs: dict[str, str]= {}
    for node in importantNodes:
        nodeCounter[node] = node.getOutCount()
    for node in SafeNode:
        # print(pnodes[node.id])
        if "value" in pnodes[node.id]:  # could be done with Nodes, but this seems simpler
            if node.kind in ("List","Tuple"):
                curString += "v" + str(node.id) + "_var_ =" + genStatement(node, VideoStart, AudioStart, pathrem)
            else:
                curString += "v" + str(node.id) + "_var_ =" + str(pnodes[node.id]["value"]) + "\n"
        elif node.id in (VideoEnd, AudioEnd):
            val = "video" if node.id == VideoEnd else "audio"
            if not val == pathrem:
                if node.inNodes[0].lines[0].argout.node in (VideoStart,AudioStart):
                    val2 = "video" if node.inNodes[0].lines[0].argout.node == VideoStart else "audio"
                    val += "=" + val2
                else:
                    val += "=" + "v" + str(node.inNodes[0].lines[0].argout.node) + "_var_\n"
                curString += val
            pass
            # curString += "v" + str(node.id) + "=" + node.kind.split(" ")[0] + "\n"
        elif node.kind in funcs:
            curString += "v" + str(node.id) + "_var_ =" +genStatement(node, VideoStart, AudioStart, pathrem)
        elif node.kind == "Output":
            curString += "return v"+str(node.inNodes[0].lines[0].argout.node) + "_var_"
            break;
        elif Path(CUSTOMS_DIR / f'{node.kind.replace(CUSTOM_PRE, "")}.json').is_file():
            if not funcDefs.get(node.kind):
                with open(Path(CUSTOMS_DIR / f'{node.kind.replace(CUSTOM_PRE, "")}.json'), 'r') as fiel:
                    custNode = json.load(fiel)
                    filenodes = custNode["nodes"]
                    filelinks = custNode["links"]
                    output = None
                    for d,filenode in enumerate(filenodes):
                        if filenode["kind"] == "Output":
                            output = d
                    a,_,relys=genCustNode(filenodes,filelinks,output,node.kind.replace(CUSTOM_PRE, "").replace(" ","_"))
                    funcDefs[node.kind]=a
                    funcDefs=relys|funcDefs
            curString += "v" + str(node.id) + "_var_ =" + genStatement(node, VideoStart, AudioStart, pathrem)
        for inNodei in node.getInNodes():
            inNode = nodeObjs[inNodei.node]
            nodeCounter[inNode] -= 1
            if nodeCounter[inNode] == 0:
                if inNode.id not in (VideoEnd,VideoStart,AudioEnd,AudioStart):
                    val = "v" + str(inNode.id) + "_var_"
                    curString += "del " + val + "\n"
    return curString, funcDefs

def getImportantNodes(toDoNodes,nodeObjs):
    importantNodes:list[Node]=[]
    while len(toDoNodes) > 0:
        node = toDoNodes.pop()
        inArgs = node.inNodes
        for inArg in inArgs:
            for line in inArg.lines:
                newnode = nodeObjs[line.argout.node]
                if newnode not in importantNodes and newnode not in toDoNodes:
                    toDoNodes.append(newnode)
            # print(toDoNodes)
        importantNodes.append(node)
    return importantNodes

def orderNodes(importantNodes,nodeObjs):
    nodeCounter: dict[Node, int] = {}
    for node in importantNodes:
        nodeCounter[node] = node.getInCount()
    toDoNodes = [node for node, deg in nodeCounter.items() if deg == 0]
    SafeNode = []
    while toDoNodes:
        node = toDoNodes.pop()
        SafeNode.append(node)
        outNodes = node.getOutNodes()
        for outNode in outNodes:
            nxt = nodeObjs[outNode.node]
            if nxt in nodeCounter:
                nodeCounter[nxt] -= 1
                if nodeCounter[nxt] == 0:
                    toDoNodes.append(nxt)
            else:
                print("Skipped",nxt)

    if (len(SafeNode) != len(importantNodes)):
        print("Loop Found")
        return []
    return SafeNode



#In the rewrite I should make a node class, and then make each custom node be a sub class, then I can implement handlers more easily.
def collectNodes(pnodes,plinks,enforce=True):
    ven, aen,asn,vsn=0,0,0,0
    nodeObjs: dict[int, Node] ={}
    VideoEnd, AudioEnd,VideoStart,AudioStart = None,None,None,None
    for index, node in enumerate(pnodes):
        if node["kind"] == "Video End":
            ven+=1
            VideoEnd = index
            #print(index,node)
        if node["kind"] == "Audio End":
            aen+=1
            AudioEnd = index
            #print(index,node)
        if node["kind"] == "Video Start":
            vsn+=1
            VideoStart = index
            #print(index,node)
        if node["kind"] == "Audio Start":
            asn+=1
            AudioStart = index
            #print(index,node)
        if funcs.get(node["kind"]):
            args=[]
            for arg in funcs[node["kind"]]["args"]:
                args.append(Argument(arg["name"], arg["type"], index))
                #print(arg)
            rets = []
            for ret in funcs[node["kind"]]["returns"]:
                rets.append(Output(ret, index))
            nodeObjs[index] = Node(node["kind"], args, rets,index)
        elif Path(CUSTOMS_DIR/f'{node["kind"].replace(CUSTOM_PRE,"")}.json').is_file():
            with open(Path(CUSTOMS_DIR/f'{node["kind"].replace(CUSTOM_PRE,"")}.json'), 'r') as fiel:
                custNode = json.load(fiel)
            args = []
            #print(custNode)
            for arg in custNode["args"]:
                args.append(Argument(arg, "Unknown", index))
                # print(arg)
            rets = []
            for ret in ("output",):
                rets.append(Output(ret, index))
            nodeObjs[index] = Node(node["kind"], args, rets, index)
        else:
            kind = node["kind"]
            if kind in ("Number", "Integer","Python","Any"):
                args=[]
                out = [Output("Num", index, value=node["value"])]
            elif kind in ("List","Tuple"):
                args=[]
                for a in range(node["value"]):
                    args.append(Argument("", "Element", index))
                args.append(Argument("+", "Button", index))

                out = [Output("list", index, value=node["value"])]
            elif kind in ("Video End", "Audio End"):
                args=[Argument(kind, "End", index)]
                out = []
            elif kind in ("Video Start", "Audio Start"):
                args = []
                out = [Output("Start", index, value=kind)]
            elif kind in ("Argument","Output"):
                if enforce:
                    raise RuntimeError("You can not run a function definition")
                elif kind == "Argument":
                    args = []
                    out = [Output("Arg", index, value=node["value"])]
                elif kind == "Output":
                    args = [Argument(kind, "End", index)]
                    out = []

            else:
                args = []
                out = []
                #print(node["kind"])
            #print(kind)
            nodeObjs[index] = Node(kind, args, out, index)
            print(nodeObjs[index])
    for index, ((n1,a1), (n2,a2)) in enumerate(plinks):
        #print((n1,a1, n2,a2))
        node1 = nodeObjs[n1]
        node2 = nodeObjs[n2]
        arg1=node1.getarg(a1)
        arg2=node2.getarg(a2)
        if isinstance(arg1, Argument):
            linkObj = Line(arg2,arg1)
        else:
            linkObj = Line(arg1, arg2)
    return nodeObjs, ven, aen,asn,vsn, VideoStart, AudioStart, VideoEnd, AudioEnd


def run(sender, app_data, user_data):
    if dpg.get_value("autoShowTerm"):
        dpg.show_item("Console")
    input_path=dpg.get_value("File Input")
    out_path=dpg.get_value("File Out")
    if not(input_path and out_path):
        return
    nodes = dpg.get_item_children(EDITOR, 1) or []
    links = dpg.get_item_children(EDITOR, 0) or []
    pnodes, plinks = parse(nodes,links)
    nodeObjs, ven, aen, asn, vsn, VideoStart, AudioStart, VideoEnd, AudioEnd = collectNodes(pnodes,plinks)
    if not (vsn==1 and asn==1 and ven==1 and aen==1):
        raise ValueError("Must be one and only one of each of the following: Video End, Audio End, Video Start, Audio Start")
    importantNodesV = getImportantNodes([nodeObjs[VideoEnd]],nodeObjs)
    importantNodesA = getImportantNodes([nodeObjs[AudioEnd]],nodeObjs)
    SafeNodeV = orderNodes(importantNodesV,nodeObjs)
    SafeNodeA = orderNodes(importantNodesA,nodeObjs)
    runstrV, funcsV = selPath(importantNodesV, pnodes, SafeNodeV, VideoEnd, AudioEnd, VideoStart, AudioStart, nodeObjs, "audio")
    runstrA, funcsA = selPath(importantNodesA, pnodes, SafeNodeA, VideoEnd, AudioEnd, VideoStart, AudioStart, nodeObjs, "video")
    print("Video Run")

    print(runstrV)
    print("Audio Run")

    print(runstrA)
    #return
    customNodes = ""
    seen = set()

    for val in list(funcsA.values()) + list(funcsV.values()):
        if val not in seen:
            customNodes += val + "\n"
            seen.add(val)
    print("Shared Functions")

    print(customNodes)
    expectedMul = dpg.get_value("expectedMul")/100
    gpu_fraction = dpg.get_value("gpu_fraction")/100
    gpu_prop_for_stor = dpg.get_value("gpu_prop_for_stor")/100
    extrarowspace = dpg.get_value("extrarowspace")
    decode_chunk = dpg.get_value("decode_chunk")
    inter_qp = dpg.get_value("inter_qp")
    slicedim = dpg.get_value("slicedim")
    allowShapeChange = dpg.get_value("allowShapeChange")
    p = Process(target=applyFTT, args=(input_path, out_path, runstrV,runstrA,customNodes, expectedMul,gpu_fraction, gpu_prop_for_stor, extrarowspace,decode_chunk, inter_qp,slicedim,allowShapeChange))
    p.start()

    #Not liking how the terminal works

    #def worker():
    #    try:
    #        applyFTT(input_path, out_path, runstrV, runstrA, customNodes, expectedMul,
    #                 gpu_fraction, gpu_prop_for_stor, extrarowspace,
    #                 decode_chunk, inter_qp, slicedim, allowShapeChange)
    #        torch.cuda.empty_cache()
    #    except Exception:
    #        traceback.print_exc()
    #    finally:
    #        gc.collect()
    #        torch.cuda.empty_cache()
    #        print("allocated:", torch.cuda.memory_allocated() / 2 ** 20, "MB",
    #              "reserved:", torch.cuda.memory_reserved() / 2 ** 20, "MB")


    #threading.Thread(target=worker, daemon=True).start()
if __name__ == '__main__':
    def filesel(sender, app_data, user_data):
        print("Sender: ", sender)
        print("App Data: ", app_data)
        dpg.set_value("File Input", list(app_data["selections"].values())[0])


    video_exts = [".mp4", ".mov", ".mkv", ".webm", ".avi", ".flv"]
    with dpg.file_dialog(directory_selector=False, show=False,file_count=1, callback=filesel, id="file_dialog_id", width=700,
                         height=400):
        dpg.add_file_extension(".*")
        dpg.add_file_extension("", color=(195, 203, 208, 255))
        for ext in video_exts:
            dpg.add_file_extension(ext, color=(0, 255, 0, 255), custom_text="[Detected Video]")

    with dpg.window(label="Main", tag="main"):
        with dpg.table(header_row=False,resizable=True,policy=dpg.mvTable_SizingStretchProp):
            dpg.add_table_column(init_width_or_weight=1.5)
            dpg.add_table_column(init_width_or_weight=3)
            dpg.add_table_column(init_width_or_weight=1)
            with dpg.table_row():
                with dpg.group():
                    dpg.add_text("Nodes")
                    dpg.add_input_text(label="Filter (inc, -exc)", callback=callback,user_data="NodeSearch")
                    with dpg.child_window(height=400, resizable_y=True, border=True):
                        with dpg.filter_set(tag="NodeSearch"):
                            for func in funcs:

                                r=funcs[func]["returns"][0]
                                s=func+"("
                                ma = len(funcs[func]["args"])-1
                                for i, arg in enumerate(funcs[func]["args"]):
                                    s+=arg["name"]
                                    s+=": "
                                    s+=arg["type"]
                                    if not arg["required"] :
                                        s+=" = " + str(arg["default"])
                                    if i!=ma:
                                        s+=", "

                                s+=") -> " +r
                                color = (255,255,255)
                                if r=="Tensor":
                                    color =  (255,127,255)
                                if r=="bool":
                                    color =  (127,127,255)
                                with dpg.group(filter_key=f"{func} {s} {r}",horizontal=True):
                                    a=dpg.add_text(f"{func}",color=color)
                                    b=dpg.add_button(label="V",callback=opentextbox,user_data=func)
                                    with dpg.tooltip(b):
                                        dpg.add_text("Attempt to view documentation")
                                    with dpg.tooltip(a):
                                        dpg.add_text(s)
                                    with dpg.drag_payload(parent=a, drag_data=func, payload_type="item"):
                                        dpg.add_text(func,color=color)
                    dpg.add_text("Special")
                    dpg.add_input_text(label="Filter (inc, -exc)", callback=callback,user_data="VarSearch")
                    with dpg.child_window(height=-1,border=True):
                        with dpg.filter_set(tag="VarSearch"):
                            for stri in SIMPLE_NODES.keys():
                                with dpg.group(filter_key=stri):
                                    a=dpg.add_text(stri)
                                    with dpg.drag_payload(parent=a, drag_data=stri, payload_type="item"):
                                        a=dpg.add_text(stri,color=(127,127,255))


                with dpg.child_window(tag="NodeEditorOuter",drop_callback=drop_cb,payload_type="item",border=False):
                    with dpg.group():
                        with dpg.child_window(tag="Console",label="Console",resizable_y=True,height=200,show=False):
                            dpg.add_button(label="Clear",callback=lambda: dpg.delete_item("Term", children_only=True))
                            dpg.add_separator()
                            with dpg.child_window(tag="Term",horizontal_scrollbar=True):
                                pass
                        with dpg.child_window(tag="NodeEditorInner",border=False):
                            with dpg.node_editor(tag=EDITOR,minimap=True,
                                callback=link_cb,
                                delink_callback=delink_cb):
                                pass

                with dpg.child_window():
                    with dpg.group():
                        with dpg.child_window(height=300, resizable_y=True, border=True):
                            dpg.add_text("Save/load")
                            dpg.add_input_text(label="Name", tag="SaveName")
                            dpg.add_button(label="Save", callback=save_selected)
                            dpg.add_separator()
                            with dpg.group(tag="SavedList"):
                                pass
                        with dpg.child_window(border=True):
                            dpg.add_text("Settings/Run")
#expectedMul=1,gpu_fraction=0.8, gpu_prop_for_stor=0.65, extrarowspace = 3,decode_chunk=32, inter_qp=14
                            with dpg.group(horizontal=True):
                                dpg.add_input_text(tag="File Input",hint="input",width=-110)
                                dpg.add_button(label="Select Input",width=100,callback=lambda: dpg.show_item("file_dialog_id"))
                            dpg.add_input_text(tag="File Out",hint="output filename",width=-1)
                            with dpg.group(horizontal=True):
                                dpg.add_button(label="Run",callback=run)
                                dpg.add_input_int(tag="slicedim",width=65,label="Slice Dimension",min_clamped=True,max_clamped=True,default_value=2,min_value=0,max_value=3)

                            dpg.add_text("Target Allotted GPU percentage")
                            dpg.add_slider_float(width=-1, tag="gpu_fraction", format="%.1f%%", default_value=80,min_value=0, max_value=100)

                            dpg.add_text("Proportion of GPU for video storage")
                            dpg.add_slider_float(width=-1, tag="gpu_prop_for_stor", format="%.1f%%", default_value=65,min_value=0, max_value=100)

                            dpg.add_text("Number of frames decoded at a time")
                            dpg.add_input_int(width=-1, tag="decode_chunk", default_value=32)

                            dpg.add_text("Extra Working Rows")
                            dpg.add_input_float(width=-1, tag="extrarowspace", default_value=3)

                            dpg.add_text("Compression Factor")
                            dpg.add_slider_int(width=-1, tag="inter_qp", default_value=14,min_value=0, max_value=51)
                            dpg.add_checkbox(tag="allowShapeChange",label="ALlow Shape Changes",default_value=False,callback=lambda sender, app_data: dpg.configure_item("Size Increase", show=app_data))
                            dpg.add_checkbox(tag="showTerm",label="Show Console",default_value=False,callback=lambda sender, app_data: dpg.configure_item("Console", show=app_data))
                            dpg.add_checkbox(tag="autoShowTerm",label="Auto Show Console",default_value=True)

                            with dpg.group(tag="Size Increase",show=False):
                                dpg.add_text("Expected Size Increase")
                                dpg.add_slider_float(width=-1,tag="expectedMul",format="%.1f%%",default_value=0,min_value=0,max_value=400)




def delete_selected(sender=None, app_data=None):
    for link in dpg.get_selected_links(EDITOR):
        dpg.delete_item(link)
    for node in dpg.get_selected_nodes(EDITOR):
        delNode(node)
if __name__ == '__main__':
    #console = GUIConsole.Term("Term")
    #sys.stdout = console
    #sys.stderr = GUIConsole.ErrorStream(console)
    with dpg.handler_registry():
        dpg.add_key_press_handler(dpg.mvKey_Delete, callback=delete_selected)
    dpg.show_viewport()
    dpg.set_primary_window("main",True)
    def on_load():
        refresh_saved()

    dpg.set_frame_callback(3, callback=on_load)
    dpg.start_dearpygui()
    dpg.destroy_context()


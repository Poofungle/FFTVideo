import json

import GUINew
import NodeCompile.NodeParts
import dearpygui.dearpygui as dpg

from NodeCompile.CustomParts import ArgumentNode, OutputNode


def getCallName(kind: str):
    if kind.startswith("aten::"):
        return "torch.ops.aten."+kind.split("aten::",2)[1]
    if kind.startswith(GUINew.CUSTOM_PRE):
        return kind.split(GUINew.CUSTOM_PRE)[1]
    raise RuntimeError(f"Unknown kind {kind}")
class FunctionalNode(NodeCompile.NodeParts.Node):
    @classmethod
    def fromParsed(cls,kind,index,node,vals=None):
        args = []
        for arg in node["args"]:
            args.append((arg["name"], arg["type"]))
        rets = []
        for ret in node["returns"]:
            rets.append((ret, ret))
        return cls(kind,index,args,rets,vals)

    @classmethod
    def genGraphNode(cls, vals=None,kind=None):

        atts=[]
        funcn = kind
        for i, arg in enumerate(GUINew.funcs[funcn]["args"]):
            if arg["required"]:
                att = (lambda: dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Input, shape=dpg.mvNode_PinShape_CircleFilled),lambda name=arg["name"]:dpg.add_text(name))
                atts.append(att)
            else:
                att = (lambda: dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Input, shape=dpg.mvNode_PinShape_Circle) ,lambda name=arg["name"]: dpg.add_text(name))
                atts.append(att)
        for i, out in enumerate(GUINew.funcs[funcn]["returns"]):
            att = (lambda: dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Output),
                   lambda name=out: dpg.add_text(f"-> {name}"))
            atts.append(att)
        return atts

    def genP2(self,flag):
        lines = self.getRelysOn(flag, True)
        lin = [line.input for line in lines]
        linset = set(lin)
        if not len(linset) == len(lin):
            raise RuntimeError("Values from the same channel go to the same node input")
        return f'{getCallName(self.kind)}({", ".join([f"{line.input.name} = {line.output.outId}" for line in self.getRelysOn(flag,True)])})'


class CustomNode(FunctionalNode):
    @classmethod
    def fromParsed(cls,kind,index,node,vals=None):
        with open(GUINew.CUSTOMS_DIR / f"{kind.split(GUINew.CUSTOM_PRE)[1]}.json") as f:
            data = json.load(f)
            if kind not in NodeCompile.NodeParts.custNodeDefs:
                pnodes = data["nodes"]
                plinks = data["links"]
                nodeObjs, collectedNodes,g = GUINew.collectNodes(pnodes, plinks, (ArgumentNode,OutputNode))
                for i, node in collectedNodes[ArgumentNode]:
                    node.prop()
                for i, node in collectedNodes[OutputNode]:
                    node.prop()
                custN = g.getAllNodeFlaged("__CustomNodeBuilder__")
                SafeNode = NodeCompile.NodeParts.orderNodes(custN, "__CustomNodeBuilder__")
                curS = NodeCompile.NodeParts.compileNodes(SafeNode, "__CustomNodeBuilder__")
                defString = f"def {getCallName(kind)}({', '.join([f'{node.value}' for i, node in collectedNodes[ArgumentNode]])}):\n"
                for line in curS.splitlines():
                    defString += f"\t{line}\n"
                defString += f"\treturn {', '.join([f'{node.value}' for i, node in collectedNodes[OutputNode]])}"
                NodeCompile.NodeParts.custNodeDefs[kind] = defString
            args = []
            for arg in data["args"]:
                args.append((arg, "*"))
            rets = []
            for ret in data["rets"]:
                rets.append((ret, "*"))
            return cls(kind,index,args,rets,vals)


    @classmethod
    def genGraphNode(cls, vals=None,kind=None):
        atts=[]
        with open(GUINew.CUSTOMS_DIR / f"{kind.split(GUINew.CUSTOM_PRE)[1]}.json") as f:
            data = json.load(f)
            for nodeEntry in data["nodes"]:
                type = nodeEntry["kind"]
                if type == "Argument":
                    att = (lambda: dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Input,
                                            shape=dpg.mvNode_PinShape_CircleFilled),
                           lambda name=nodeEntry["value"]: dpg.add_text(name))
                    atts.append(att)

            for nodeEntry in data["nodes"]:
                type = nodeEntry["kind"]
                if type == "Output":
                    val = nodeEntry.get("value")
                    att = (lambda: dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Output,
                                                      shape=dpg.mvNode_PinShape_CircleFilled),
                           lambda name=val: dpg.add_text(f"-> {name}"))
                    atts.append(att)
            att = (lambda: dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Static),
                   lambda: dpg.add_button(label="Explode",
                               callback=lambda s: (GUINew.drop_cb(0, "(LoadNSave)" + kind.split(GUINew.CUSTOM_PRE)[1], 0),
                                                 GUINew.delNode(dpg.get_item_parent(dpg.get_item_parent(s))))))
            atts.append(att)
        return atts

import json

import GUINew
import NodeCompile.NodeParts
import dearpygui.dearpygui as dpg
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
        return f'{self.kind}({", ".join([f"{line.input.name} = {line.output.outId}" for line in self.getRelysOn(flag,True)])})'


class CustomNode(FunctionalNode):





    @classmethod
    def fromParsed(cls,kind,index,node,vals=None):
        with open(GUINew.CUSTOMS_DIR / f"{kind.split(GUINew.CUSTOM_PRE)[1]}.json") as f:
            data = json.load(f)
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

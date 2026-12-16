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
        return cls(kind,index,args,[(kind,kind)],vals)

    default_value = ''
    @classmethod
    def getWidget(cls, vals):
        return dpg.add_input_text(width=80, hint="[0,1,2]", default_value=vals)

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
    @classmethod
    def valFromGraph(cls, attributes):
        return dpg.get_value(dpg.get_item_children(attributes[0], 1)[0])

    def genStatement(self):
        return f"v{self.id}_var_ = {self.value}"
from NodeCompile.NodeParts import StartNode, EndNode
import dearpygui.dearpygui as dpg

from NodeCompile.ValuedNodes import ValuedNode


class ArgumentNode(StartNode):
    def getVal2Use(self):
        return {"__CustomNodeBuilder__"}
    default_value = ''

    def genP2(self, flag):
        return f'{self.value}'
    @classmethod
    def valFromGraph(cls, attributes):
        return dpg.get_value(dpg.get_item_children(attributes[0], 1)[0])

    @classmethod
    def fromParsed(cls,kind,index,node,vals=None):
        return cls(kind,index,[],[(vals,"*")],vals)

    @classmethod
    def genGraphNode(cls, vals=None, kind=None):
        if vals is None:
            vals = cls.default_value
        return [(lambda: dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Output), lambda: dpg.add_input_text(width=80, default_value=vals))]

class OutputNode(EndNode):
    default_value = ''
    def genP1(self, flag):
        return f'{self.value}'

    def getVal2Use(self):
        return {"__CustomNodeBuilder__"}

    @classmethod
    def valFromGraph(cls, attributes):
        return dpg.get_value(dpg.get_item_children(attributes[0], 1)[0])

    @classmethod
    def genGraphNode(cls, vals=None, kind=None):
        if vals is None:
            vals = cls.default_value
        return [(lambda: dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Input),
                 lambda: dpg.add_input_text(width=80, default_value=vals))]

    @classmethod
    def fromParsed(cls, kind, index, node, vals=None):
        return cls(kind, index, [(vals, "*")],[], vals)

class CommentNode(ValuedNode):
    @classmethod
    def getWidget(cls, vals):

        with dpg.child_window(resizable_x=True,resizable_y=True,width=100,height=30):
            dpg.add_input_text(
                multiline=True,
                width=-1,
                height=-1,
                tab_input=True,
                default_value=vals,
            )


    @classmethod
    def valFromGraph(cls, attributes):
        return dpg.get_value(dpg.get_item_children(dpg.get_item_children(attributes[0], 1)[0],1)[0])


    @classmethod
    def genGraphNode(cls, vals=None,kind=None):
        if vals is None:
            vals = cls.default_value
        return [(lambda: dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Static), lambda: cls.getWidget(vals))]
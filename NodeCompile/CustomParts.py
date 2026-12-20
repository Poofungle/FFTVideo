from torchgen.api.functionalization import attributes

from NodeCompile import NodeParts
from NodeCompile.NodeParts import StartNode, EndNode
import dearpygui.dearpygui as dpg

from NodeCompile.ValuedNodes import ValuedNode, ListNode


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


class PythonNode(ListNode):
    def __repr__(self):
        return f"{self.kind}{self.getRelysOn()} connected to ({[n.node for n in self.getRelyers()]})"

    def getarg(self, index: int):
        if index < len(self.inputs):
            return self.inputs[index]
        return self.outputs[index - len(self.inputs) - 1]

    @classmethod
    def fromParsed(cls, kind, index, node, vals=None):
        args = []
        outs = []
        for a in vals[0]:
            args.append((a, "*"))
        for a in vals[1]:
            outs.append((a, "*"))
        return cls(kind, index, args, outs, vals)



    @classmethod
    def valFromGraph(cls, attributes):
        ins = []
        outs = []
        for attr in attributes:
            if dpg.get_item_configuration(attr)["attribute_type"]==0:
                ins.append(dpg.get_value(dpg.get_item_children(dpg.get_item_children(attr, 1)[0],1)[0]))
            if dpg.get_item_configuration(attr)["attribute_type"]==1:
                outs.append(dpg.get_value(dpg.get_item_children(dpg.get_item_children(attr, 1)[0],1)[0]))

        #print(dpg.get_value(dpg.get_item_children(dpg.get_item_children(attributes[-1], 1)[0], 1)[0]))
        return [ins,outs,dpg.get_value(dpg.get_item_children(dpg.get_item_children(attributes[-1], 1)[0], 1)[0])]



    default_value = [[""],[""],""]

    @classmethod
    def remove_list_input(cls, attr_id):
        for link in dpg.get_item_children(dpg.get_item_parent(dpg.get_item_parent(attr_id)), slot=0) or []:
            cfg = dpg.get_item_configuration(link)
            if cfg["attr_1"] == attr_id or cfg["attr_2"] == attr_id:
                dpg.delete_item(link)
        dpg.delete_item(attr_id)

    @classmethod
    def getWidget(cls, vals):
        with dpg.group(horizontal=True) as b:
            inputt = dpg.get_item_parent(b)
            dpg.add_input_text(hint="Name",width=80,default_value=vals)
            dpg.add_button(label="D", callback=lambda: cls.remove_list_input(inputt))
        return b

    @classmethod
    def getWidgetb(cls, vals):
        with dpg.child_window(resizable_x=True, resizable_y=True, width=100, height=30):
            dpg.add_input_text(
                multiline=True,
                width=-1,
                height=-1,
                tab_input=True,
                default_value=vals,
            )

    @classmethod
    def add_list_input(cls, sender, app_data):
        btn_attr = dpg.get_item_parent(dpg.get_item_parent(sender))
        node = dpg.get_item_parent(btn_attr)
        attributes = dpg.get_item_children(node,1)
        befr = None
        for attr in attributes:
            if dpg.get_item_configuration(attr)["attribute_type"]==1:
                befr = attr
                break
        if befr is None:
            befr = btn_attr
        with dpg.node_attribute(parent=node, before=befr, attribute_type=dpg.mvNode_Attr_Input):
            cls.getWidget("")


    def genP2(self,flag):

        #should make this logic ----
        lines = self.getRelysOn(flag, True)
        lin = [line.input for line in lines]
        linset = set(lin)
        if not len(linset) == len(lin):
            raise RuntimeError("Values from the same channel go to the same node input")
        #---- global


        #create a function - I am considering changing this from a "Python block" to some sort of func call thing. Not sure yet
        curS = self.value[-1]
        args=self.value[0]
        outs=self.value[1]
        defString = f"def v{self.id}_func({', '.join([f'{arg}' for arg in args])}):\n"
        for line in curS.splitlines():
            defString += f"\t{line}\n"
        defString += f"\treturn {', '.join([f'{out}' for out in outs])}"
        NodeParts.custNodeDefs[f'v{self.id}_func'] = defString

        return f'v{self.id}_func({", ".join([f"{line.input.name} = {line.output.outId}" for line in self.getRelysOn(flag,True)])})'


    @classmethod
    def add_list_output(cls, sender, app_data):
        btn_attr = dpg.get_item_parent(dpg.get_item_parent(sender))
        node = dpg.get_item_parent(btn_attr)
        with dpg.node_attribute(parent=node, before=btn_attr, attribute_type=dpg.mvNode_Attr_Output):
            cls.getWidget("")

    @classmethod
    def buttons(cls):
        with dpg.group(horizontal=True) as b:
            dpg.add_button(label="+ Add input", callback=cls.add_list_input)
            dpg.add_button(label="+ Add output", callback=cls.add_list_output)

    @classmethod
    def genGraphNode(cls, vals=None, kind=None):
        if vals is None:
            vals = cls.default_value
        atts= []
        for val in vals[0]:
            atts.append((lambda: dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Input), lambda valu=val: cls.getWidget(valu)))
        for val in vals[1]:
            atts.append((lambda: dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Output), lambda valu=val: cls.getWidget(valu)))
        atts.append((lambda: dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Static), lambda : cls.buttons()))
        atts.append((lambda: dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Static), lambda valu=vals[-1]: cls.getWidgetb(valu)))
        return atts






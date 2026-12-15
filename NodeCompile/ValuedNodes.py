from dearpygui.dearpygui import mvNode_Attr_Output

import NodeCompile.NodeParts
import dearpygui.dearpygui as dpg


class ValuedNode(NodeCompile.NodeParts.Node):


    default_value = ''
    @classmethod
    def getWidget(cls, vals):
        return dpg.add_input_text(width=80, hint="[0,1,2]", default_value=vals)

    @classmethod
    def genGraphNode(cls, vals=None,kind=None):
        if vals is None:
            vals = cls.default_value
        return [(lambda: dpg.node_attribute(attribute_type=mvNode_Attr_Output), lambda: cls.getWidget(vals))]

    @classmethod
    def valFromGraph(cls, attributes):
        return dpg.get_value(dpg.get_item_children(attributes[0], 1)[0])

    def genStatement(self):
        return f"v{self.id}_var_ = {self.value}"

class IntegerNode(ValuedNode):
    default_value = 0
    @classmethod
    def getWidget(cls, vals):
        return dpg.add_input_int(width=80,default_value=vals)

class DoubleNode(ValuedNode):
    default_value = 0.0
    @classmethod
    def getWidget(cls, vals):
        return dpg.add_input_double(width=80,default_value=vals)

class ListNode(ValuedNode):
    @classmethod
    def valFromGraph(cls, attributes):
        return len(attributes)-2

    default_value = 1

    @classmethod
    def remove_list_input(cls,attr_id):
        for link in dpg.get_item_children(dpg.get_item_parent(dpg.get_item_parent(attr_id)), slot=0) or []:
            cfg = dpg.get_item_configuration(link)
            if cfg["attr_1"] == attr_id or cfg["attr_2"] == attr_id:
                dpg.delete_item(link)
        dpg.delete_item(attr_id)

    @classmethod
    def getWidget(cls,vals):
        with dpg.group(horizontal=True) as b:
            inputt = dpg.get_item_parent(b)
            dpg.add_text("element")
            dpg.add_button(label="D", callback=lambda: cls.remove_list_input(inputt))
        return b

    @classmethod
    def add_list_input(cls,sender, app_data):
        btn_attr = dpg.get_item_parent(sender)
        node = dpg.get_item_parent(btn_attr)
        with dpg.node_attribute(parent=node, before=btn_attr, attribute_type=dpg.mvNode_Attr_Input):
            cls.getWidget(0)

    @classmethod
    def genGraphNode(cls, vals=None, kind=None):
        if vals is None:
            vals = cls.default_value

        return [(lambda: dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Input), lambda: cls.getWidget(0))]*vals+[
         (lambda: dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Static), lambda: dpg.add_button(label="+ Add item", callback=cls.add_list_input)),
         (lambda: dpg.node_attribute(attribute_type=mvNode_Attr_Output), lambda: dpg.add_text("list"))]



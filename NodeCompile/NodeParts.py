import dearpygui.dearpygui as dpg

class Socket:
    def __init__(self, node: Node, name: str, type: str, direction: str, index: int):
        self.node: Node = node
        self.name: str = name
        self.type: str = type
        self.direction: str = direction
        self.index: int = index
        self.links: list[Link] = []
    def __repr__(self) -> str:
        return f"{self.node.id}.{self.name}"


class Input(Socket):
    def __init__(self, node: Node, name: str, type: str, index: int):
        super().__init__(node, name, type, "input", index)


class Output(Socket):
    def __init__(self, node: Node, name: str, type: str, index: int):
        super().__init__(node, name, type, "output", index)
    @property
    def outId(self) -> str:
        return f"v{self.node.id}_var_{self.index}"


class Link:
    def __init__(self, output: Output, input: Input):
        self.output: Output = output
        self.input: Input = input
        output.links.append(self)
        input.links.append(self)

class Node:
    @classmethod
    def genGraphNode(cls,vals=None,kind=None):
        return [(lambda: dpg.mvNode_Attr_Static, lambda: dpg.add_text("Node has been untyped"))]

    @classmethod
    def valFromGraph(cls, attributes):
        return None
    def __init__(self, kind: str, id: int, inputs: list[tuple[str, str]], outputs: list[tuple[str, str]],vals=None):
        self.kind: str = kind
        self.id: int = id
        self.value = vals
        self.inputs: list[Input] = [
            Input(self, name, typee, i)
            for i, (name, typee) in enumerate(inputs)
        ]

        self.outputs: list[Output] = [
            Output(self, name, typee, i)
            for i, (name, typee) in enumerate(outputs)
        ]

    def genStatement(self) -> str:
        return "#Not implemented yet"

    def getRelyersN(self):
        i = 0
        for out in self.outputs:
            i += len(out.links)
        return i

    def getRelyers(self):
        outputss = []
        for out in self.outputs:
            for line in out.links:
                outputss.append(line.input)
        return outputss

    def getRelysOnN(self):
        i = 0
        for inn in self.inputs:
            i += len(inn.links)
        return i

    def getRelysOn(self):
        inputss = []
        for inn in self.inputs:
            for line in inn.links:
                inputss.append(line.output)
        return inputss

class StartNode(Node):
    @classmethod
    def genGraphNode(cls, vals=None,kind=None):
        t = kind.split(" ")[1].capitalize()
        return [(lambda: dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Output), lambda: dpg.add_text(t))]
class EndNode(Node):
    @classmethod
    def genGraphNode(cls, vals=None,kind=None):
        t = kind.split(" ")[1].capitalize()
        return [(lambda: dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Input), lambda: dpg.add_text(t))]

import dearpygui.dearpygui as dpg

allInAll = []
def clearAllInAll():
    global allInAll
    allInAll = []

def getAllFlaged(kind):
    flaged = []
    for nodeOrLink in allInAll:
        if hasFlag(nodeOrLink,kind):
            flaged.append(nodeOrLink)
    return flaged

def hasFlag(nodeOrLink,kind):
    if len(nodeOrLink.flagdown) == 0 or len(nodeOrLink.flagup) == 0:
        if kind in nodeOrLink.flagdown or kind in nodeOrLink.flagup:
            return True
    else:
        if kind in nodeOrLink.flagdown & nodeOrLink.flagup:
            return True
    return False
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
        allInAll.append(self)
        self.flagup: set=set()
        self.flagdown: set=set()
        self.output: Output = output
        self.input: Input = input
        output.links.append(self)
        input.links.append(self)

class Node:
    def getarg(self,index:int):
        if index < len(self.inputs):
            return self.inputs[index]
        return self.outputs[index - len(self.inputs)]
    def getArgs(self):
        nodes = []
        for inn in self.inputs:
            for line in inn.links:
                nodes.append(line.output)
        return nodes
    @classmethod
    def genGraphNode(cls,vals=None,kind=None):
        return [(lambda: dpg.mvNode_Attr_Static, lambda: dpg.add_text("Node has been untyped"))]

    @classmethod
    def valFromGraph(cls, attributes):
        return None

    @classmethod
    def fromParsed(cls,kind,index,node,vals=None):
        raise NotImplementedError

    def __repr__(self):
        return f"{self.kind} connected to ({[n.node for n in self.getRelyers()]})"

    def __init__(self, kind: str, id: int, inputs: list[tuple[str, str]], outputs: list[tuple[str, str]],vals=None):
        self.kind: str = kind
        self.id: int = id
        self.value = vals
        self.flagup: set=set()
        self.flagdown: set=set()
        self.inputs: list[Input] = [
            Input(self, name, typee, i)
            for i, (name, typee) in enumerate(inputs)
        ]

        self.outputs: list[Output] = [
            Output(self, name, typee, i)
            for i, (name, typee) in enumerate(outputs)
        ]
        allInAll.append(self)

    def genStatement(self,flag) -> str:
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
    def prop(self):

        touse = {self.value} if self.value else {self.kind.split(" ")[0]}
        print(touse)
        toDoNodes: list[Node] = [self]
        exploredNodes = set()
        while len(toDoNodes) > 0:
            nnode = toDoNodes.pop()
            nnode.flagdown = nnode.flagdown | touse
            for out in nnode.outputs:
                for line in out.links:
                    line.flagdown = line.flagdown | touse
            for out in nnode.getRelyers():
                if not out.node in exploredNodes and not out.node in toDoNodes:
                    toDoNodes.append(out.node)
        print(f"Done Prop on {self.kind}")
    @classmethod
    def fromParsed(cls,kind,index,node,vals=None):
        return cls(kind,index,[],[(kind,"Tensor")],vals)

    @classmethod
    def genGraphNode(cls, vals=None,kind=None):
        t = kind.split(" ")[0].capitalize()
        return [(lambda: dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Output), lambda: dpg.add_text(t))]
class EndNode(Node):
    def prop(self):
        touse = {self.value} if self.value else {self.kind.split(" ")[0]}
        toDoNodes: list[Node] = [self]
        exploredNodes = set()
        while len(toDoNodes) > 0:
            nnode = toDoNodes.pop()
            nnode.flagup = nnode.flagup | touse
            for inn in nnode.inputs:
                for line in inn.links:
                    line.flagup = line.flagup | touse
            for inn in nnode.getRelysOn():
                if not inn.node in exploredNodes and not inn.node in toDoNodes:
                    toDoNodes.append(inn.node)
        print(f"Done Prop on {self.kind}")
    @classmethod
    def fromParsed(cls, kind, index, node, vals=None):
        return cls(kind, index, [(kind, "Tensor")], [], vals)

    @classmethod
    def genGraphNode(cls, vals=None,kind=None):
        t = kind.split(" ")[1].capitalize()
        return [(lambda: dpg.node_attribute(attribute_type=dpg.mvNode_Attr_Input), lambda: dpg.add_text(t))]

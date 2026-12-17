from __future__ import annotations
import dearpygui.dearpygui as dpg

class Graph:
    def __init__(self):
        self.allInAll = []
    def clearAllInAll(self):
        self.allInAll.clear()

    def getAllFlaged(self,kind):
        flaged = []
        for nodeOrLink in self.allInAll:
            if hasFlag(nodeOrLink, kind):
                flaged.append(nodeOrLink)
        return flaged

    def getAllNodeFlaged(self,kind):
        flaged = []
        for nodeOrLink in self.allInAll:
            if isinstance(nodeOrLink, Node):
                if hasFlag(nodeOrLink, kind):
                    flaged.append(nodeOrLink)
        return flaged

custNodeDefs = {}
def clea2Set():
    global custNodeDefs
    custNodeDefs.clear()






def compileNodes(orderedNodes, flag):
    remaining = {}
    for node in orderedNodes:
        for out in node.outputs:
            i=0
            for l in out.links:
                if hasFlag(l, flag):
                    if hasFlag(l.input.node,flag): #This hopefully removed Extra
                        i+=1
            remaining[out]=i
    lines = []
    for node in orderedNodes:
        lines.append(node.genStatement(flag))
        dead = []
        for out in node.getRelysOn(flag):
            remaining[out] -= 1
            if remaining[out] == 0 and out.outId not in dead:
                dead.append(out.outId)
        #Don't keep things that are unused
        for out in node.outputs:
            if remaining.get(out) == 0 and out.outId not in dead:
                dead.append(out.outId)
        if dead:
            lines.append("del " + ", ".join(dead))
    return "\n".join(lines)


def hasFlag(nodeOrLink,kind):
    if kind is None:
        return True
    if len(nodeOrLink.flagdown) == 0 or len(nodeOrLink.flagup) == 0:
        if kind in nodeOrLink.flagdown or kind in nodeOrLink.flagup:
            return True
    else:
        if kind in nodeOrLink.flagdown & nodeOrLink.flagup:
            return True
    return False

def orderNodes(importantNodes,flag):
    nodeCounter: dict[Node, int] = {}
    for node in importantNodes:
        nodeCounter[node] = node.getRelysOnN(flag)
    toDoNodes = [node for node, deg in nodeCounter.items() if deg == 0]
    SafeNode = []
    while toDoNodes:
        node = toDoNodes.pop()
        SafeNode.append(node)
        #outNodes = node.getOutputs()
        outNodes = node.getRelyers(flag)
        for outNode in outNodes:
            nxt = outNode.node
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
        return f"v{self.node.id}_o{self.index}"


class Link:
    def __init__(self, output: Output, input: Input):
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

    def genP1(self, flag):
        p1 = ", ".join([out.outId for out in self.outputs])
        return p1

    def genP2(self, flag):
        return f'Not defined yet {self.kind}'

    def genStatement(self, flag) -> str:
        return f"{self.genP1(flag)} = {self.genP2(flag)}"

    def getRelyersN(self,flag=None):
        if flag:
            i = 0
            for out in self.outputs:
                for line in out.links:
                    if hasFlag(line, flag):
                        i += 1
            return i
        i = 0
        for out in self.outputs:
            i += len(out.links)
        return i


    def getRelyers(self,flag=None):
        if flag:
            outputss = []
            for out in self.outputs:
                for line in out.links:
                    if hasFlag(line, flag):
                        outputss.append(line.input)
            return outputss
        outputss = []
        for out in self.outputs:
            for line in out.links:
                outputss.append(line.input)
        return outputss

    def getRelysOnN(self,flag=None):
        if flag:
            i = 0
            for inn in self.inputs:
                for line in inn.links:
                    if hasFlag(line, flag):
                        i += 1
            return i
        i = 0
        for inn in self.inputs:
            i += len(inn.links)
        return i

    def getRelysOn(self,flag=None,getLines=False):
        if flag:
            inputss = []
            for inn in self.inputs:
                for line in inn.links:
                    if hasFlag(line, flag):
                        if getLines:
                            inputss.append(line)
                        else:
                            inputss.append(line.output)
            return inputss
        inputss = []
        for inn in self.inputs:
            for line in inn.links:
                if getLines:
                    inputss.append(line)
                else:
                    inputss.append(line.output)
        return inputss

class StartNode(Node):

    def genP2(self, flag):
        #should move to value based
        return f'{self.kind.split(" ")[0].lower()}\ndel {self.kind.split(" ")[0].lower()}' #Might remove del statement

    def getVal2Use(self):
        return {self.value} if self.value else {self.kind.split(" ")[0]}

    def prop(self):
        touse = self.getVal2Use()
        print(touse)
        toDoNodes: list[Node] = [self]
        exploredNodes = set()
        while len(toDoNodes) > 0:
            nnode = toDoNodes.pop()

            exploredNodes.add(nnode)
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
    def genP1(self, flag):
        return f'{self.kind.split(" ")[0].lower()}'

    def genP2(self, flag):
        if len(self.getRelysOn(flag))!=1:
            raise RuntimeError("Two inputs with same channel going to same end")
        return f'{self.getRelysOn(flag)[0].outId}'



    def getVal2Use(self):
        return {self.value} if self.value else {self.kind.split(" ")[0]}

    def prop(self):
        touse = self.getVal2Use()
        toDoNodes: list[Node] = [self]
        exploredNodes = set()
        while len(toDoNodes) > 0:
            nnode = toDoNodes.pop()
            exploredNodes.add(nnode)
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

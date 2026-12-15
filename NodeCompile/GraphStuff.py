class Argument():
    def __init__(self, name, type,nodeid:int,lines:list[Line] = None):
        self.name = name
        self.type = type
        if lines is not None:
            self.lines = lines
        else:
            self.lines = []
        self.node = nodeid
    def addline(self, line: Line):
        self.lines.append(line)
    def __repr__(self):
        return f'{self.name} with lines {self.lines}'
class Output():
    def __init__(self,type,nodeid:int,value=None,lines:list[Line] = None):
        self.type = type
        if lines is not None:
            self.lines = lines
        else:
            self.lines = []
        self.node = nodeid
        self.value = value
    def addline(self,line:Line):
        self.lines.append(line)
class Node():
    def __init__(self, kind, inNodes:list[Argument], outputs:list[Output], id):
        self.kind = kind
        self.inNodes= inNodes
        self.id =id
        self.outputs = outputs
    def genStatement(self):
        return str(self.id) + " = "+ "Lol Just a test and u suck"
    def getarg(self,index:int):
        if index < len(self.inNodes):
            return self.inNodes[index]
        return self.outputs[index - len(self.inNodes)]
    def getArgs(self):
        nodes = []
        for inn in self.inNodes:
            for line in inn.lines:
                nodes.append(line.argout)
        return nodes
    def getInCount(self):
        i = 0
        for inn in self.inNodes:
            i+=len(inn.lines)
        return i

    def getOutCount(self):
        i = 0
        for out in self.outputs:
            i+=len(out.lines)
        return i

    def getOutputs(self):
        nodes = []
        for out in self.outputs:
            for line in out.lines:
                nodes.append(line.argin)
        return nodes






    def __repr__(self):
        return f'{self.kind} with arguments {self.inNodes}'
class Line():
    def __init__(self, argout:Output, argin:Argument):
        self.argout = argout
        self.argin = argin
        self.argin.addline(self)
        self.argout.addline(self)
    def __repr__(self):
        return f'{self.argout.type} on {self.argout.node} to {self.argin.name} on {self.argin.node}'

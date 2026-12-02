for element in network.elements():
    net = nets[element.name]
    branches = _branches(element, entries, systems, state)
    branchings[element.name] = build_branching(
        element.name, net.output, branches, net.release
    )
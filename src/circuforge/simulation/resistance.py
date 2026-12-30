"""DC test between two net contacts, with the generator and DC rail unplugged."""
from dataclasses import dataclass
from itertools import combinations, combinations_with_replacement
from math import fsum
from typing import Literal

from circuforge.domain.schematic import Schematic
from circuforge.synthesis.schematic_ac import branches


@dataclass(frozen=True)
class Resistance:
    status: Literal["measured", "short", "open", "nonlinear"]
    ohms: float | None = None


def _reduce(conductance: dict[str, dict[str, float]], a: str, b: str) -> Resistance:
    """Kron reduction of a passive network to the two current test terminals."""
    if a == b:
        return Resistance("short", 0.)
    graph = {node: edges.copy() for node, edges in conductance.items()}
    for node in sorted(set(graph) - {a, b}):
        edges = graph.pop(node)
        total = fsum(edges.values())
        for other in edges:
            del graph[other][node]
        # Positive star-mesh updates avoid subtracting nearly equal voltages
        # for a milliohm branch beside a very high resistance.
        for left, right in combinations(edges, 2):
            added = edges[left] * edges[right] / total
            value = graph[left].get(right, 0.) + added
            graph[left][right] = graph[right][left] = value
    if b not in graph[a]:
        return Resistance("open")
    # Voltage across the reduced pair per ampere of DC test current.
    return Resistance("measured", 1. / graph[a][b])


def resistance_table(sheet: Schematic) -> dict[tuple[str, str], Resistance]:
    """Resolve the passive DC equivalent. Refuse bias-dependent subnetworks."""
    parts = branches(sheet, transient=True)
    nets = sheet.nets()
    labels = sorted(set(nets.values()))
    group = {net: net for net in labels}
    pins = {part.ref: tuple(nets[p] for p in part.pins) for part in sheet.parts}
    for part in parts:
        if part.kind == "L":
            left, right = (group[n] for n in pins[part.ref])
            group = {n: left if g == right else g for n, g in group.items()}

    graph = {node: {} for node in sorted(set(group.values()))}
    active = set()
    for part in parts:
        nodes = tuple(group[n] for n in pins[part.ref])
        if part.kind in "DQMUTWSB":
            active.update(nodes)
            if part.kind == "U" and len(nodes) == 3:
                # Legacy amplifiers have an implicit ground return. A
                # powered amplifier already includes its explicit rails.
                active.add(group["GND"])
        elif part.kind == "R":
            a, b = nodes
            if a != b:
                value = graph[a].get(b, 0.) + 1. / part.value
                graph[a][b] = graph[b][a] = value
        # C is open at DC. J1 and P1 are disconnected external sources.
    # A resistor attached to an active subnetwork may have an unknown
    # parallel path. Do not silently remove such devices from the reading.
    pending = list(active)
    while pending:
        node = pending.pop()
        for other in graph[node]:
            if other not in active:
                active.add(other)
                pending.append(other)
    results = {}
    for left, right in combinations_with_replacement(labels, 2):
        a, b = group[left], group[right]
        if a != b and a in active and b in active:
            result = Resistance("nonlinear")
        else:
            result = _reduce(graph, a, b)
        results[left, right] = result
    return results

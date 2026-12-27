"""Independent exact nodal check of the passive meter on seeded resistor networks."""
from fractions import Fraction
from itertools import combinations
from random import Random

from circuforge.domain.schematic import Schematic
from circuforge.simulation.resistance import resistance_table


def inverse_at_ground(matrix: list[list[Fraction]]) -> list[list[Fraction]]:
    # Solve all unit-current excitations against the last (ground) node.
    n = len(matrix) - 1
    work = [list(row[:-1]) + [Fraction(i == j) for j in range(n)] for i, row in enumerate(matrix[:-1])]
    for i in range(n):
        pivot = work[i][i]
        work[i] = [x / pivot for x in work[i]]
        for j in range(n):
            if i != j:
                factor = work[j][i]
                work[j] = [x - factor*y for x, y in zip(work[j], work[i])]
    return [row[n:] + [Fraction()] for row in work] + [[Fraction()]*(n+1)]


def run() -> None:
    rng = Random(18)
    worst, pairs = 0., 0
    for index in range(64):
        n = 3 + index % 10
        edges = [(i, i+1) for i in range(n-1)]
        edges += [tuple(rng.sample(range(n), 2)) for _ in range(19-len(edges))]
        anchors = {0: "J1.1", 1: "J1.2", n-1: "J1.3"}
        matrix = [[Fraction() for _ in range(n)] for _ in range(n)]
        s = Schematic().add("J", (0, 0))
        for number, (a, b) in enumerate(edges, 1):
            ohms = rng.choice(["0.001", "1", "47", "1000", "2200", "47000", "1000000", "1000000000000"])
            g = 1 / Fraction(ohms)
            matrix[a][a] += g
            matrix[b][b] += g
            matrix[a][b] -= g
            matrix[b][a] -= g
            ref = f"R{number}"
            s = s.add("R", (number % 5, number // 5)).edit(ref, value=ohms)
            for pin, node in enumerate((a, b), 1):
                name = f"{ref}.{pin}"
                if node in anchors:
                    s = s.connect(anchors[node], name)
                else:
                    anchors[node] = name
        nets = s.nets()
        labels = [nets[anchors[i]] for i in range(n)]
        exact = inverse_at_ground(matrix)
        results = resistance_table(s)
        for i, j in combinations(range(n), 2):
            reference = float(exact[i][i]+exact[j][j]-2*exact[i][j])
            measured = results[tuple(sorted((labels[i], labels[j])))].ohms
            error = abs(measured-reference) / reference
            if not error < 1e-12:
                raise ValueError(f"Network {index}, nodes {i}/{j} expected {reference}, got {measured}")
            worst = max(worst, error)
            pairs += 1
    print(f"64 networks, {pairs} pairs, max relative error {worst:.4g}")


if __name__ == "__main__":
    run()

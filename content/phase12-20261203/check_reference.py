"""Two transparent synthetic reference calculations for the Phase 12 comparison."""
from math import hypot, isclose

def water_step(grid):
    if len(grid) != 3 or any(len(row) != 3 for row in grid):
        raise ValueError("Expected a 3 by 3 grid")
    if any(type(value) is not int or value < 0 for row in grid for value in row):
        raise ValueError("Expected nonnegative integer units")
    shares = [[value // 16 for value in row] for row in grid]
    result = []
    for y in range(3):
        row = []
        for x in range(3):
            arriving = (shares[(y-1)%3][x] + shares[(y+1)%3][x]
                        + shares[y][(x-1)%3] + shares[y][(x+1)%3])
            row.append(grid[y][x] - 4*shares[y][x] + arriving)
        result.append(row)
    return result

def main():
    start = [[16,0,15],[0,0,0],[0,0,0]]
    first = water_step(start)
    second = water_step(first)
    assert first == [[12,1,16],[1,0,0],[1,0,0]]
    assert second == [[13,2,12],[1,0,1],[1,0,1]]
    assert all(sum(map(sum, grid)) == 31 for grid in [start,first,second])
    assert sum(map(sum, second)) + 3*3 == 40
    values, deviations = [0,25], [3,4]
    weights = [1/(s*s) for s in deviations]
    mean = sum(v*w for v,w in zip(values,weights))/sum(weights)
    residual = abs(values[1]-values[0])/hypot(*deviations)
    assert isclose(mean,9.0) and isclose(residual,5.0)
    print("Two water updates conserve 31 units; weighted mean 9, residual 5.")

if __name__ == "__main__":
    main()

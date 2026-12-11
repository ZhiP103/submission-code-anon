# Algorithm S2. Terrain normalisation of plot point clouds

```
INPUT:  plot clouds (x, y, z), point density
OUTPUT: height-normalised plot clouds, ground plane parameters

1  split each plot cloud into grid cells and keep the k lowest points of every cell as candidates
2  fit a local normal to the neighbourhood of each candidate and keep the candidates whose normal is close to vertical
3  fit the plane z = a x + b y + c to the retained candidates with a robust estimator
4  subtract the fitted plane surface from every point to obtain the height above ground
5  label points whose height is below the ground threshold as ground points
6  write the normalised cloud and the plane parameters
7  return the normalised clouds
```

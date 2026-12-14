Escape Road - Stage 3: isometric city + scrolling camera + police chase
-----------------------------------------------------------------------
Controls:  A / D  or  LEFT / RIGHT  steer
           SPACE                    handbrake (drift!)
           SPACE (when busted)      restart
           ESC                      quit

Install:   pip install pygame
Run:       python escape_road_iso.py

HOW THE "3D" LOOK WORKS
-----------------------
The game itself is plain 2D: every car and building has a normal (x, y)
position on a flat top-down map. Only when DRAWING do we convert (x, y, z)
to screen pixels with a simple isometric formula (see Camera.project).
Buildings and cars are "boxes": we project the corners and draw a top face
plus the two side faces that face the viewer, each with its own shade.

HOW THE SCROLLING WORKS
-----------------------
The camera is just an (x, y) point in the world that smoothly follows the
player. Everything is drawn relative to it. The city is infinite: each
block of buildings is generated from its grid coordinates (i, j) using a 
seeded random generator, so it looks the same every time you come back.

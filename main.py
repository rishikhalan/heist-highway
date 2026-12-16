"""
ESCAPE ROAD  (no classes)  -  CLASS 4: ISOMETRIC 3D
=======================================================================
New ideas today:
  * the isometric projection (two formulas!), boxes made from polygons, the painter's algorithm
  * drawing order (sort by x + y), tyre marks

Controls: Same as class 3, but now in 3D.
Run:      python class4_isometric.py

Look for the comments that say  >>> NEW IN CLASS 4  - that is today's code.
"""

import math
import random

import pygame

# ======================================================================
# 1. SETTINGS  (numbers you can change to tweak the game)
# ======================================================================
WIDTH, HEIGHT = 1000, 700      # window size in pixels
FPS = 60                       # frames per second

# colours are (red, green, blue), each from 0 to 255
WHITE = (255, 255, 255)
GOLD = (250, 210, 60)
RED = (255, 80, 80)
GREEN = (120, 230, 140)
GREY = (160, 166, 184)
DARK = (24, 26, 38)
ACCEL = 520                    # how fast the car speeds up
BRAKE = 950                    # how fast the car slows down
CRUISE_SPEED = 560             # the speed the car drives at all by itself
MAX_CRUISE = 880               # the cruise speed never goes above this
SPEED_RAMP = 3.0               # the cruise speed grows by this much every second

# the city: roads run along the lines x = 0, 760, 1520 ... and y = 0, 760, ...
BLOCK = 760                    # distance between road centre-lines
ROAD_W = 260                   # width of a road
HALF_R = ROAD_W // 2           # half of the road width
LOT = BLOCK - ROAD_W           # size of one city block (the land between roads)
SIDEWALK = 18                  # width of the pavement around a block

ROAD_COLOR = (66, 68, 76)
GRASS_COLOR = (134, 192, 92)
SIDEWALK_COLOR = (206, 208, 204)
BUILDING_COLORS = [(196, 78, 78), (150, 205, 232), (232, 226, 200),
                   (120, 150, 196), (210, 150, 90), (170, 120, 170)]
# >>> NEW IN CLASS 4
# isometric view: these 3 numbers turn (x, y, height) into a 3D-looking picture
ISO_X = 0.375
ISO_Y = 0.1875
ISO_Z = 0.5

# ======================================================================
# 2. SETUP  (start pygame and make the window)
# ======================================================================
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Escape Road")
clock = pygame.time.Clock()
font = pygame.font.SysFont("couriernew,courier,monospace", 24, bold=True)
small_font = pygame.font.SysFont("couriernew,courier,monospace", 18, bold=True)
big_font = pygame.font.SysFont("couriernew,courier,monospace", 64, bold=True)


# ======================================================================
# 3. HELPER FUNCTIONS  (small tools used everywhere)
# ======================================================================
def draw_text(text, text_font, color, x, y, center=False):
    """Write some text on the screen."""
    image = text_font.render(text, True, color)
    rect = image.get_rect()
    if center:
        rect.center = (x, y)
    else:
        rect.topleft = (x, y)
    screen.blit(image, rect)


def clamp(value, low, high):
    """Keep a number between low and high."""
    if value < low:
        return low
    if value > high:
        return high
    return value


def angle_diff(a, b):
    """The shortest turn (in radians) that takes angle b to angle a."""
    return (a - b + math.pi) % (2 * math.pi) - math.pi
def draw_bar(x, y, width, height, fraction, color):
    """A bar that is full when fraction is 1 and empty when it is 0."""
    pygame.draw.rect(screen, DARK, (x, y, width, height), border_radius=6)
    inner = int((width - 8) * clamp(fraction, 0, 1))
    pygame.draw.rect(screen, color, (x + 4, y + 4, inner, height - 8), border_radius=4)
    pygame.draw.rect(screen, WHITE, (x, y, width, height), 3, border_radius=6)
# >>> NEW IN CLASS 4
def lerp(a, b, t):
    """A number that is part of the way from a to b (t = 0 gives a, t = 1 gives b)."""
    return a + (b - a) * t


def shade(color, factor):
    """Make a colour darker (factor < 1) or lighter (factor > 1)."""
    return (min(255, int(color[0] * factor)),
            min(255, int(color[1] * factor)),
            min(255, int(color[2] * factor)))


# ======================================================================
# 4. VEHICLES  (every car is just a dictionary!)
# ======================================================================
# The "recipe" for each kind of car: size, weight, health, handling...
CAR_TYPES = {
    "street": {
        "name": "STREET RACER", "desc": "Balanced all-rounder.",
        "length": 66, "width": 34, "height": 11, "cab_length": 30, "cab_height": 10,
        "radius": 27, "mass": 1.0, "hp": 100, "armour": 0.8,
        "color": (240, 196, 50), "glass": (44, 58, 86),
        "turn": 2.8, "grip": 7.0, "speed": 1.0,
    },
}


def make_vehicle(x, y, angle, kind):
    """Build a new vehicle (a dictionary) from the recipe called `kind`."""
    stats = CAR_TYPES[kind]
    vehicle = {
        "kind": kind,
        "stats": stats,
        "x": x, "y": y,              # where it is in the world
        "angle": angle,              # which way its nose points (radians)
        "vx": 0.0, "vy": 0.0,        # its velocity (speed in x and in y)
        "steer": 0.0,                # the steering wheel (eases toward the key press)
        "braking": False,            # True while the brake lights are on
        "hp": stats["hp"],           # health
        # >>> NEW IN CLASS 4
        "last_skid": None,           # where the wheels were last frame (for tyre marks)
    }
    return vehicle


def forward_speed(v):
    """How fast the vehicle is moving along the direction of its nose."""
    return v["vx"] * math.cos(v["angle"]) + v["vy"] * math.sin(v["angle"])


def side_speed(v):
    """How fast the vehicle is sliding sideways."""
    return -v["vx"] * math.sin(v["angle"]) + v["vy"] * math.cos(v["angle"])


def drive(v, dt, steer, target, handbrake):
    """
    The car physics (the heart of the game!).
    steer = -1 (left), 0, or +1 (right).  target = the speed we want.
    """
    stats = v["stats"]
    grip = stats["grip"]

    # two arrows: forward (where the nose points) and right (across the car)
    fx, fy = math.cos(v["angle"]), math.sin(v["angle"])
    rx, ry = -fy, fx

    # split the velocity into FORWARD speed and SIDEWAYS speed
    forward = v["vx"] * fx + v["vy"] * fy
    side = v["vx"] * rx + v["vy"] * ry

    # speed up or slow down toward the target speed
    v["braking"] = handbrake or target < forward - 40
    if forward < target:
        forward = min(target, forward + ACCEL * dt)
    else:
        forward = max(target, forward - BRAKE * dt)

    # the handbrake: less grip, so the car slides (a DRIFT!)
    if handbrake:
        grip = 1.6
        if forward > 0:
            forward = max(0, forward - 240 * dt)

    # the tyres kill some of the sideways speed every frame
    side = side * max(0, 1 - grip * dt)

    # put forward and sideways back together into one velocity
    v["vx"] = fx * forward + rx * side
    v["vy"] = fy * forward + ry * side

    # steering: the wheel eases toward the key press
    v["steer"] = v["steer"] + (steer - v["steer"]) * min(1.0, 9 * dt)
    speed = abs(forward)
    authority = clamp(speed / 170, 0.3, 1.0) * (1 - 0.3 * clamp(speed / 900, 0, 1))
    turn = stats["turn"] * (1.3 if handbrake else 1.0)
    direction = 1 if forward >= -5 else -1          # steering flips when reversing
    v["angle"] += v["steer"] * turn * authority * direction * dt

    # finally, move!
    v["x"] += v["vx"] * dt
    v["y"] += v["vy"] * dt


# ======================================================================
# 5. GAME DATA  (the lists and dictionaries that hold the game)
# ======================================================================
game = {"state": "play", "car_type": "street"}   # everything about this run
car = make_vehicle(380, -48, math.pi, "street")  # the player's car
camera = {"x": 380.0, "y": -48.0}               # where the camera is looking
game["best"] = 0
# >>> NEW IN CLASS 4
camera["zoom"] = 1.0                            # 1 = normal, bigger = closer
camera["shift_x"] = 0                           # moves the picture on the window
camera["shift_y"] = 0
skids = []                                      # tyre marks on the road
blocks = {}                                     # city blocks we already built


# ======================================================================
# 6. THE CITY  (buildings are made on demand, as the car drives)
# ======================================================================
def make_block(i, j):
    """Build the 4 buildings of city block (i, j). Same i, j = same buildings."""
    rnd = random.Random((i * 73856093) ^ (j * 19349663))   # a "seeded" random maker
    half = LOT / 2
    left = i * BLOCK + HALF_R          # top-left corner of this block
    top = j * BLOCK + HALF_R
    buildings = []
    for a in range(2):
        for b in range(2):
            x0 = left + a * half + 22 + rnd.randint(0, 20)
            y0 = top + b * half + 22 + rnd.randint(0, 20)
            width = half - 44 - rnd.randint(0, 36)
            depth = half - 44 - rnd.randint(0, 36)
            buildings.append({
                "x0": x0, "y0": y0, "x1": x0 + width, "y1": y0 + depth,
                "height": rnd.choice([50, 70, 90, 120, 160, 200]),
                "color": rnd.choice(BUILDING_COLORS),
            })
    return buildings


def get_block(i, j):
    """Get the buildings of block (i, j). Build them the first time only."""
    if (i, j) not in blocks:
        blocks[(i, j)] = make_block(i, j)
    return blocks[(i, j)]


def on_road(x, y):
    """True if the point is on a road (not inside a city block)."""
    mx = (x - HALF_R) % BLOCK
    my = (y - HALF_R) % BLOCK
    return not (mx < LOT and my < LOT)


def random_road_point(min_dist, max_dist):
    """A random spot on a road, between min_dist and max_dist away from the car."""
    for attempt in range(20):
        angle = random.uniform(0, 2 * math.pi)
        dist = random.uniform(min_dist, max_dist)
        x = car["x"] + math.cos(angle) * dist
        y = car["y"] + math.sin(angle) * dist
        if on_road(x, y):
            return (x, y)
    return None


def blocks_in_view(reach):
    """A list of (i, j) numbers of all the blocks within `reach` of the camera."""
    i0 = math.floor((camera["x"] - reach) / BLOCK)
    i1 = math.floor((camera["x"] + reach) / BLOCK)
    j0 = math.floor((camera["y"] - reach) / BLOCK)
    j1 = math.floor((camera["y"] + reach) / BLOCK)
    result = []
    for i in range(i0, i1 + 1):
        for j in range(j0, j1 + 1):
            result.append((i, j))
    return result


# ======================================================================
# 7. COLLISIONS
# ======================================================================
def collide_with_buildings(v):
    """
    Push vehicle v out of any building it touches.
    Returns how hard it hit (the impact speed) and where.
    """
    biggest = 0.0
    hit_x, hit_y = v["x"], v["y"]
    r = v["stats"]["radius"]
    i0 = math.floor((v["x"] - HALF_R) / BLOCK)
    j0 = math.floor((v["y"] - HALF_R) / BLOCK)
    for i in (i0, i0 + 1):
        for j in (j0, j0 + 1):
            for b in get_block(i, j):
                # the point on the building that is closest to the car's centre
                qx = clamp(v["x"], b["x0"], b["x1"])
                qy = clamp(v["y"], b["y0"], b["y1"])
                dx, dy = v["x"] - qx, v["y"] - qy
                dist2 = dx * dx + dy * dy
                if dist2 >= r * r:
                    continue                           # not touching
                if dist2 > 0.000001:
                    dist = math.sqrt(dist2)
                    nx, ny = dx / dist, dy / dist      # direction away from the wall
                    push = r - dist
                else:                                  # the centre is INSIDE the building
                    gaps = [(v["x"] - b["x0"], -1, 0), (b["x1"] - v["x"], 1, 0),
                            (v["y"] - b["y0"], 0, -1), (b["y1"] - v["y"], 0, 1)]
                    gap, nx, ny = min(gaps)
                    push = gap + r
                v["x"] += nx * push                    # move the car out of the wall
                v["y"] += ny * push
                into_wall = v["vx"] * nx + v["vy"] * ny
                if into_wall < 0:                      # it was driving INTO the wall
                    if -into_wall > biggest:
                        biggest, hit_x, hit_y = -into_wall, qx, qy
                    v["vx"] -= 1.3 * into_wall * nx    # bounce off
                    v["vy"] -= 1.3 * into_wall * ny
    return biggest, hit_x, hit_y


# ======================================================================
# 8. DRAWING
# ======================================================================
# >>> NEW IN CLASS 4
def project(x, y, z=0):
    """
    Turn a world position (x, y, height z) into a window position.
    This is the isometric projection: the three magic numbers do all the work.
    """
    sx = (x - y - (camera["x"] - camera["y"])) * ISO_X * camera["zoom"]
    sy = ((x + y - (camera["x"] + camera["y"])) * ISO_Y - z * ISO_Z) * camera["zoom"]
    return (sx + WIDTH / 2 + camera["shift_x"], sy + HEIGHT / 2 + camera["shift_y"])


# ---------------- the ground ----------------
# >>> NEW IN CLASS 4
def draw_quad(color, x0, y0, x1, y1, z=0):
    """A flat rectangle lying on the ground (or at height z)."""
    corners = [project(x0, y0, z), project(x1, y0, z), project(x1, y1, z), project(x0, y1, z)]
    pygame.draw.polygon(screen, color, corners)


def draw_ground():
    """Roads, pavements, grass and a yellow line down every road (isometric view)."""
    screen.fill(ROAD_COLOR)
    for i, j in blocks_in_view(2000):
        left = i * BLOCK + HALF_R
        top = j * BLOCK + HALF_R
        draw_quad(shade(ROAD_COLOR, 0.76), left - 4, top - 4, left + LOT + 4, top + LOT + 4)
        draw_quad(SIDEWALK_COLOR, left, top, left + LOT, top + LOT)
        draw_quad(GRASS_COLOR, left + SIDEWALK, top + SIDEWALK,
                  left + LOT - SIDEWALK, top + LOT - SIDEWALK)
        # a yellow line along the middle of the road next to this block
        pygame.draw.line(screen, (232, 188, 40), project(i * BLOCK, top), project(i * BLOCK, top + LOT), 3)
        pygame.draw.line(screen, (232, 188, 40), project(left, j * BLOCK), project(left + LOT, j * BLOCK), 3)


def draw_skids():
    """Tyre marks left on the road by drifting cars."""
    for mark in skids:
        pygame.draw.line(screen, (40, 42, 48), project(mark["x1"], mark["y1"]),
                         project(mark["x2"], mark["y2"]), 3)


def add_tire_marks(v):
    """If the car is sliding sideways, leave tyre marks behind its back wheels."""
    fx, fy = math.cos(v["angle"]), math.sin(v["angle"])
    if abs(side_speed(v)) > 130 and math.hypot(v["vx"], v["vy"]) > 180 and not v.get("dead"):
        wheels = []
        for s in (-1, 1):
            wheels.append((v["x"] - fx * 22 - fy * s * 14, v["y"] - fy * 22 + fx * s * 14))
        if v["last_skid"] is not None:
            for old, new in zip(v["last_skid"], wheels):
                skids.append({"x1": old[0], "y1": old[1], "x2": new[0], "y2": new[1], "life": 6.0})
        # >>> NEW IN CLASS 4
        v["last_skid"] = wheels
    else:
        v["last_skid"] = None


def update_skids(dt):
    """Tyre marks slowly fade away."""
    for mark in skids:
        mark["life"] -= dt
    # a LIST COMPREHENSION: build a new list that keeps only the marks that are still alive
    # (and [-800:] keeps at most the newest 800). skids[:] = ... changes the list in place.
    skids[:] = [m for m in skids if m["life"] > 0][-800:]


# ---------------- vehicles ----------------
# >>> NEW IN CLASS 4
def draw_box(cx, cy, angle, length, width, z0, h, color, windows=False):
    """
    Draw a 3D box (a building, or a part of a car) in the isometric view.
    (cx, cy) = centre on the ground, z0 = height of its bottom, h = how tall it is.
    """
    c, s = math.cos(angle), math.sin(angle)
    half_l, half_w = length / 2, width / 2
    # the 4 corners of the box's footprint on the ground
    corners = []
    for lx, ly in ((half_l, half_w), (half_l, -half_w), (-half_l, -half_w), (-half_l, half_w)):
        corners.append((cx + lx * c - ly * s, cy + lx * s + ly * c))
    # the walls: we only draw the ones that face the camera
    for k in range(4):
        x1, y1 = corners[k]
        x2, y2 = corners[(k + 1) % 4]
        wall_len = math.hypot(x2 - x1, y2 - y1)
        nx, ny = (y2 - y1) / wall_len, -(x2 - x1) / wall_len     # an arrow pointing away from the wall
        if nx * ((x1 + x2) / 2 - cx) + ny * ((y1 + y2) / 2 - cy) < 0:
            nx, ny = -nx, -ny                                    # make sure it points OUT of the box
        if nx + ny <= 0.05:
            continue                                             # this wall faces away: skip it
        light = 0.55 + 0.25 * max(0, nx) + 0.15 * max(0, ny)     # walls facing the light are brighter
        wall = [project(x1, y1, z0), project(x2, y2, z0), project(x2, y2, z0 + h), project(x1, y1, z0 + h)]
        pygame.draw.polygon(screen, shade(color, light), wall)
        pygame.draw.polygon(screen, shade(color, 0.6), wall, 1)
        if windows:
            z = z0 + 28
            while z + 26 < z0 + h - 12:
                ax, ay = lerp(x1, x2, 0.1), lerp(y1, y2, 0.1)
                bx, by = lerp(x1, x2, 0.9), lerp(y1, y2, 0.9)
                window = [project(ax, ay, z), project(bx, by, z),
                          project(bx, by, z + 24), project(ax, ay, z + 24)]
                pygame.draw.polygon(screen, shade((58, 78, 108), light * 1.1), window)
                z += 52
    # the roof
    roof = [project(x, y, z0 + h) for x, y in corners]
    pygame.draw.polygon(screen, shade(color, 1.08), roof)
    pygame.draw.polygon(screen, shade(color, 0.6), roof, 1)


def draw_vehicle(v):
    """Draw a car in 3D: wheels, body, cabin and lights."""
    stats = v["stats"]
    c, s = math.cos(v["angle"]), math.sin(v["angle"])
    rx, ry = -s, c
    length, width = stats["length"], stats["width"]
    color = stats["color"]
    glass = stats["glass"]
    if v.get("dead"):                    # .get() gives None if the key is missing (the player has no "dead")
        color, glass = shade(color, 0.35), (20, 20, 22)

    def at(forward, right):
        """The world position `forward` ahead and `right` to the right of the car's centre."""
        return (v["x"] + c * forward + rx * right, v["y"] + s * forward + ry * right)

    for fwd in (length * 0.31, -length * 0.31):                  # 4 wheels
        for side in (-(width / 2 - 2), width / 2 - 2):
            wx, wy = at(fwd, side)
            draw_box(wx, wy, v["angle"], 14, 7, 0, 9, (22, 22, 26))
    draw_box(v["x"], v["y"], v["angle"], length, width, 5, stats["height"], color)        # body
    cx, cy = at(-4, 0)
    draw_box(cx, cy, v["angle"], stats["cab_length"], width - 4, 5 + stats["height"],
             stats["cab_height"], glass)                                                  # cabin
    if not v.get("dead"):
        for side in (-(width / 2 - 6), width / 2 - 6):           # head lights and tail lights
            hx, hy = at(length / 2 - 1, side)
            draw_box(hx, hy, v["angle"], 3, 8, 8, 4, (255, 246, 170))
            tx, ty = at(-length / 2 + 1, side)
            tail = (255, 40, 30) if v["braking"] else (150, 22, 22)
            draw_box(tx, ty, v["angle"], 3, 8, 8, 4, tail)


# ---------------- buildings ----------------
# >>> NEW IN CLASS 4
def draw_building(b):
    """A building is a tall box with windows, and an air-conditioner on the roof."""
    cx, cy = (b["x0"] + b["x1"]) / 2, (b["y0"] + b["y1"]) / 2
    draw_box(cx, cy, 0, b["x1"] - b["x0"], b["y1"] - b["y0"], 0, b["height"], b["color"], windows=True)
    draw_box(cx, cy, 0, 30, 30, b["height"], 10, (84, 86, 94))


# ---------------- coins, bullets and particles ----------------


# ---------------- putting the picture together ----------------
# >>> NEW IN CLASS 4
def depth_of(thing):
    """The number we sort by: the first item of (depth, kind, thing)."""
    return thing[0]


def draw_world():
    """Draw everything in the right ORDER: far things first, near things last."""
    draw_ground()
    draw_skids()
    # >>> NEW IN CLASS 4
    # collect everything that has height in one list...
    things = []
    for i, j in blocks_in_view(2000):
        for b in get_block(i, j):
            things.append(((b["x0"] + b["x1"] + b["y0"] + b["y1"]) / 2, "building", b))
    things.append((car["x"] + car["y"], "vehicle", car))
    # >>> NEW IN CLASS 4
    # ...then sort it by x + y (small = far away = drawn first)
    things.sort(key=depth_of)
    for key, kind, thing in things:
        if kind == "building":
            draw_building(thing)
        # >>> NEW IN CLASS 4
        else:
            draw_vehicle(thing)


# ---------------- the screen furniture (HUD) ----------------
def score():
    return int(game["distance"] / 25) + game["bonus"]


def draw_overlay(lines):
    """Dim the screen and write some centred lines. lines = [(text, font, color), ...]"""
    dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    dim.fill((0, 0, 0, 150))
    screen.blit(dim, (0, 0))
    y = HEIGHT // 2 - 110
    for text, text_font, color in lines:
        draw_text(text, text_font, color, WIDTH // 2, y, center=True)
        y += text_font.get_height() + 14


def draw_hud():
    """Health bar, score and other numbers on top of the picture."""
    health = max(0, car["hp"]) / car["stats"]["hp"]
    color = (80, 210, 90) if health > 0.5 else (240, 190, 50) if health > 0.25 else (230, 60, 60)
    draw_bar(16, 16, 224, 26, health, color)
    draw_text(car["stats"]["name"], small_font, WHITE, 16, 48)
    draw_text("SCORE " + str(score()), font, GOLD, WIDTH - 220, 16)
    if game["state"] == "dead":
        draw_overlay([("CRASHED!", big_font, RED),
                      ("Score: " + str(score()) + "     Best: " + str(game["best"]), font, WHITE),
                      ("Press R to try again", font, GOLD)])


# ======================================================================
# 9. GAME LOGIC  (what changes from frame to frame)
# ======================================================================
def cruise_speed():
    """The speed the player's car drives at all by itself."""
    return min(MAX_CRUISE, CRUISE_SPEED + game["time"] * SPEED_RAMP)


def reset_game():
    """Start a fresh run: put every number back to where it started."""
    car.clear()                                    # empty the dictionary...
    car.update(make_vehicle(380, -48, math.pi, game["car_type"]))   # ...and fill it again
    camera["x"], camera["y"] = 380.0, -48.0
    game["state"] = "play"
    game["time"] = 0.0                             # seconds since the run began
    game["distance"] = 0.0                         # how far the car has driven
    game["bonus"] = 0                              # extra score points
    # >>> NEW IN CLASS 4
    skids.clear()


def update_player(dt, keys):
    """Read the keyboard and drive the player's car."""
    steer = 0
    if keys[pygame.K_a] or keys[pygame.K_LEFT]:
        steer -= 1
    if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
        steer += 1
    handbrake = keys[pygame.K_SPACE]
    if keys[pygame.K_s] or keys[pygame.K_DOWN]:
        target = -220 if forward_speed(car) < 40 else 0       # brake, then reverse
    else:
        target = cruise_speed() * car["stats"]["speed"]       # drive on by itself
    drive(car, dt, steer, target, handbrake)
    game["distance"] += math.hypot(car["vx"], car["vy"]) * dt


def update_camera(dt):
    """The camera glides after the car (and looks a little bit ahead)."""
    target_x = car["x"] + car["vx"] * 0.30
    target_y = car["y"] + car["vy"] * 0.30
    follow = min(1.0, 5 * dt)
    camera["x"] += (target_x - camera["x"]) * follow
    camera["y"] += (target_y - camera["y"]) * follow


def everyone():
    """A list of all the vehicles that can crash."""
    return [car]


def handle_collisions():
    """Crashes: cars against buildings (and cars against cars)."""
    for v in everyone():
        impact, hit_x, hit_y = collide_with_buildings(v)
        if impact > 120:
            v["hp"] -= impact * 0.03 * v["stats"]["armour"]


def update_play(dt, keys):
    """One step of the real game."""
    game["time"] += dt
    update_player(dt, keys)
    handle_collisions()
    # >>> NEW IN CLASS 4
    for v in everyone():
        add_tire_marks(v)
    if car["hp"] <= 0:                                   # game over!
        game["state"] = "dead"
        game["best"] = max(game["best"], score())


def update(dt, keys):
    """Everything that changes in one frame."""
    if game["state"] == "play":
        update_play(dt, keys)
    # >>> NEW IN CLASS 4
    update_skids(dt)
    update_camera(dt)


def draw():
    """Draw one picture of the game."""
    draw_world()
    draw_hud()
    pygame.display.flip()                                # show the finished picture


# ======================================================================
# 10. EVENTS AND THE MAIN LOOP
# ======================================================================
def handle_events():
    """Look at what the player did. Returns False when the game should stop."""
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return False
            if event.key == pygame.K_r:                  # R = restart
                reset_game()
    return True


reset_game()                                             # get everything ready
running = True
while running:
    dt = min(clock.tick(FPS) / 1000, 0.05)               # seconds since the last frame
    running = handle_events()                            # 1. INPUT
    keys = pygame.key.get_pressed()
    update(dt, keys)                                     # 2. UPDATE
    draw()                                               # 3. DRAW

pygame.quit()


# ====================================================================
# CLASS 4 CHALLENGES - try these before the next class!
#   1. Change ISO_X, ISO_Y and ISO_Z. What do they do to the picture?
#   2. Change the height of the cars ("height" in CAR_TYPES).
#   3. Turn windows=True off in draw_building().
#   4. Comment out things.sort(...). What goes wrong? Why?
# ====================================================================

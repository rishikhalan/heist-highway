"""
ESCAPE ROAD  (no classes)  -  CLASS 7: STORY, MENUS, CAR SELECT AND SAVING  (the finished game)
======================================================================
New ideas today:
  * game states as a state machine, a timeline cutscene, data-driven menus
  * file handling with try / except (the best score is saved), a minimap

Controls: SPACE / ENTER move through the menus.  LEFT / RIGHT / 1-4 choose a car.  C = change car after a crash.
Run:      python class7_full_game.py

Look for the comments that say  >>> NEW IN CLASS 7  - that is today's code.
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
# isometric view: these 3 numbers turn (x, y, height) into a 3D-looking picture
ISO_X = 0.375
ISO_Y = 0.1875
ISO_Z = 0.5
BULLET_SPEED = 1500            # how fast bullets fly
BULLET_LIFE = 0.9              # seconds before a bullet disappears
# >>> NEW IN CLASS 7
SAVE_FILE = "escape_road_best.txt"     # the best score is saved in this file
INTRO_LENGTH = 5.6                     # how long the bank cutscene lasts (seconds)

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
def lerp(a, b, t):
    """A number that is part of the way from a to b (t = 0 gives a, t = 1 gives b)."""
    return a + (b - a) * t


def shade(color, factor):
    """Make a colour darker (factor < 1) or lighter (factor > 1)."""
    return (min(255, int(color[0] * factor)),
            min(255, int(color[1] * factor)),
            min(255, int(color[2] * factor)))
# >>> NEW IN CLASS 7
def load_best():
    """Read the best score from the save file (0 if there is no file yet)."""
    try:
        with open(SAVE_FILE) as f:
            return int(f.read())
    except (OSError, ValueError):
        return 0


def save_best(best):
    """Write the best score into the save file."""
    try:
        with open(SAVE_FILE, "w") as f:
            f.write(str(best))
    except OSError:
        pass                      # if we cannot save, just carry on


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
        "gun_damage": 8, "fire_delay": 0.16,
    },
    "cruiser": {
        "name": "POLICE CRUISER", "desc": "",
        "length": 66, "width": 34, "height": 11, "cab_length": 30, "cab_height": 10,
        "radius": 27, "mass": 1.0, "hp": 45, "armour": 1.0,
        "color": (236, 238, 244), "glass": (30, 40, 76),
        "turn": 2.5, "grip": 6.5, "speed": 1.0,
    },
    "swat": {
        "name": "SWAT TRUCK", "desc": "",
        "length": 90, "width": 46, "height": 18, "cab_length": 42, "cab_height": 14,
        "radius": 38, "mass": 2.4, "hp": 150, "armour": 0.6,
        "color": (38, 40, 48), "glass": (70, 82, 100),
        "turn": 1.9, "grip": 5.0, "speed": 0.82,
    },
    # >>> NEW IN CLASS 7
    "gt": {
        "name": "BULLET GT", "desc": "Super fast, but fragile.",
        "length": 70, "width": 34, "height": 10, "cab_length": 26, "cab_height": 9,
        "radius": 28, "mass": 0.9, "hp": 75, "armour": 1.0,
        "color": (214, 54, 60), "glass": (40, 52, 80),
        "turn": 2.5, "grip": 6.0, "speed": 1.15, "gun_damage": 7, "fire_delay": 0.15,
    },
    "tank": {
        "name": "ROAD TANK", "desc": "Slow and heavy. Hard to kill.",
        "length": 82, "width": 42, "height": 14, "cab_length": 36, "cab_height": 12,
        "radius": 33, "mass": 2.2, "hp": 190, "armour": 0.55,
        "color": (86, 110, 70), "glass": (36, 46, 44),
        "turn": 2.1, "grip": 5.5, "speed": 0.9, "gun_damage": 18, "fire_delay": 0.30,
    },
    "rally": {
        "name": "RALLY PRO", "desc": "Sharp turns. Rapid-fire gun.",
        "length": 64, "width": 34, "height": 11, "cab_length": 30, "cab_height": 10,
        "radius": 27, "mass": 0.95, "hp": 95, "armour": 0.85,
        "color": (60, 110, 220), "glass": (30, 40, 70),
        "turn": 3.3, "grip": 8.5, "speed": 1.04, "gun_damage": 6, "fire_delay": 0.13,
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
        "last_skid": None,           # where the wheels were last frame (for tyre marks)
        "dead": False,               # True for a wrecked cop
        "burn_time": 0.0,            # how long the wreck has been burning
        "flank": 0.0,                # cops: how far to the side this cop aims
        "speed_factor": 1.0,         # cops: some are a little faster than others
        "avoid_time": 0.0,           # cops: turning away from a wall
        "avoid_dir": 1,
        "reverse_time": 0.0,         # cops: backing up
        "stuck_time": 0.0,           # cops: how long the cop has been stuck
        "last_diff": 0.0,
        "aim": angle,                # the angle the roof gun points at
        "hit_flash": 0.0,            # turns red for a moment when it is shot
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
# >>> NEW IN CLASS 7
game = {"state": "menu", "car_type": "street", "best": load_best(), "select": 0,
        "story_time": 0.0, "intro_time": 0.0, "alarm": False, "cops_sent": False}
car = make_vehicle(380, -48, math.pi, "street")  # the player's car
camera = {"x": 380.0, "y": -48.0}               # where the camera is looking
camera["zoom"] = 1.0                            # 1 = normal, bigger = closer
camera["shift_x"] = 0                           # moves the picture on the window
camera["shift_y"] = 0
skids = []                                      # tyre marks on the road
blocks = {}                                     # city blocks we already built
cops = []                                       # the police cars
coins = []                                      # coins lying on the road
bullets = []                                    # bullets in the air
particles = []                                  # smoke, sparks and fire
sprite_cache = {}                               # little circle pictures, made once
# >>> NEW IN CLASS 7
robbers = []                                    # the crew in the opening cutscene
STORY = [
    ("FIRST CITY BANK  -  11:58 PM", GOLD),
    ("", WHITE),
    ("You and your crew just emptied the vault.", WHITE),
    ("One million dollars, packed in green bags.", GREEN),
    ("", WHITE),
    ("But someone pressed the silent alarm...", RED),
    ("Now every police car in the city is after you!", RED),
    ("", WHITE),
    ("Pick your getaway car, hit the gas,", WHITE),
    ("and do NOT get caught.", WHITE),
]
STORY_LETTERS = sum(len(text) for text, color in STORY)
CAR_ORDER = ["street", "gt", "tank", "rally"]   # the cars you can choose from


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
    # >>> NEW IN CLASS 7
    if (i, j) == (0, -1):
        # the BANK: clear the land next to the road and build it there
        buildings = [b for b in buildings if b["y1"] < -380]
        buildings.append({"x0": 200, "y0": -330, "x1": 560, "y1": -150, "height": 110,
                          "color": (232, 224, 200), "bank": True})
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
def collide_vehicles(a, b):
    """Two cars are circles. If they overlap: push apart and swap speed."""
    dx, dy = b["x"] - a["x"], b["y"] - a["y"]
    dist = math.hypot(dx, dy)
    min_dist = a["stats"]["radius"] + b["stats"]["radius"]
    if dist >= min_dist or dist < 0.0001:
        return 0.0                                     # not touching
    nx, ny = dx / dist, dy / dist                      # the line between the centres
    push = min_dist - dist
    mass_a, mass_b = a["stats"]["mass"], b["stats"]["mass"]
    total = mass_a + mass_b
    a["x"] -= nx * push * (mass_b / total)             # the lighter car moves more
    a["y"] -= ny * push * (mass_b / total)
    b["x"] += nx * push * (mass_a / total)
    b["y"] += ny * push * (mass_a / total)
    closing = (b["vx"] - a["vx"]) * nx + (b["vy"] - a["vy"]) * ny
    if closing >= 0:
        return 0.0                                     # already moving apart
    j = -(1 + 0.5) * closing / (1 / mass_a + 1 / mass_b)
    a["vx"] -= j / mass_a * nx
    a["vy"] -= j / mass_a * ny
    b["vx"] += j / mass_b * nx
    b["vy"] += j / mass_b * ny
    return -closing                                    # the impact speed


# ======================================================================
# 8. DRAWING
# ======================================================================
def project(x, y, z=0):
    """
    Turn a world position (x, y, height z) into a window position.
    This is the isometric projection: the three magic numbers do all the work.
    """
    sx = (x - y - (camera["x"] - camera["y"])) * ISO_X * camera["zoom"]
    sy = ((x + y - (camera["x"] + camera["y"])) * ISO_Y - z * ISO_Z) * camera["zoom"]
    return (sx + WIDTH / 2 + camera["shift_x"], sy + HEIGHT / 2 + camera["shift_y"])
def unproject(sx, sy):
    """The opposite of project: which spot on the GROUND is under window position (sx, sy)?"""
    u = (sx - WIDTH / 2 - camera["shift_x"]) / (ISO_X * camera["zoom"])    # u = dx - dy
    v = (sy - HEIGHT / 2 - camera["shift_y"]) / (ISO_Y * camera["zoom"])   # v = dx + dy
    return (camera["x"] + (u + v) / 2, camera["y"] + (v - u) / 2)


# ---------------- the ground ----------------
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
        for wheel in wheels:
            if random.random() < 0.6:                  # a puff of tyre smoke
                add_particle("smoke", wheel[0], wheel[1], 4, random.uniform(-25, 25),
                             random.uniform(-25, 25), random.uniform(25, 55), 0.8, 7)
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
    if v["kind"] in ("cruiser", "swat") and not v["dead"]:        # flashing police lights
        phase = int(pygame.time.get_ticks() / 160 + v["flank"]) % 2
        top = 5 + stats["height"] + stats["cab_height"]
        for k, side in enumerate((-width * 0.2, width * 0.2)):
            lx, ly = at(-4, side)
            on = (phase + k) % 2 == 0
            light = ((255, 50, 50) if k == 0 else (60, 110, 255)) if on else (70, 70, 80)
            draw_box(lx, ly, v["angle"], 8, width * 0.34, top, 4, light)
    if "gun_damage" in stats and not v.get("dead"):               # the roof gun follows the mouse
        top = 5 + stats["height"] + stats["cab_height"]
        ca, sa = math.cos(v["aim"]), math.sin(v["aim"])
        draw_box(cx, cy, v["aim"], 10, 10, top, 4, (46, 48, 56))
        draw_box(cx + ca * 11, cy + sa * 11, v["aim"], 22, 4, top + 1, 3, (30, 32, 38))


# ---------------- buildings ----------------
def draw_building(b):
    """A building is a tall box with windows, and an air-conditioner on the roof."""
    cx, cy = (b["x0"] + b["x1"]) / 2, (b["y0"] + b["y1"]) / 2
    draw_box(cx, cy, 0, b["x1"] - b["x0"], b["y1"] - b["y0"], 0, b["height"], b["color"], windows=True)
    draw_box(cx, cy, 0, 30, 30, b["height"], 10, (84, 86, 94))
    # >>> NEW IN CLASS 7
    if b.get("bank"):
        draw_bank_extras(b)


def draw_bank_extras(b):
    """Door, steps, pillars, alarm light and a sign: what makes it a BANK."""
    mid = (b["x0"] + b["x1"]) / 2
    door = [project(mid - 26, b["y1"], 0), project(mid + 26, b["y1"], 0),
            project(mid + 26, b["y1"], 54), project(mid - 26, b["y1"], 54)]
    pygame.draw.polygon(screen, (88, 60, 28), door)
    pygame.draw.polygon(screen, (240, 190, 60), door, 3)
    draw_box(mid, b["y1"] + 10, 0, 90, 20, 0, 6, (205, 200, 188))             # steps
    for px in (b["x0"] + 24, b["x0"] + 80, b["x1"] - 80, b["x1"] - 24):       # pillars
        draw_box(px, b["y1"] + 8, 0, 10, 10, 0, 74, (244, 240, 228))
    alarm_on = game["alarm"] and int(pygame.time.get_ticks() / 200) % 2 == 0
    draw_box(b["x1"] - 30, b["y1"] - 30, 0, 14, 14, b["height"], 12,
             (255, 50, 50) if alarm_on else (110, 40, 40))                    # alarm light
    sx, sy = project(mid, (b["y0"] + b["y1"]) / 2, b["height"] + 34)
    label = small_font.render("FIRST CITY BANK", True, (255, 220, 90))
    plate = pygame.Rect(0, 0, label.get_width() + 24, 30)
    plate.center = (sx, sy)
    pygame.draw.rect(screen, (20, 22, 34), plate, border_radius=8)
    pygame.draw.rect(screen, (240, 190, 60), plate, 3, border_radius=8)
    screen.blit(label, (plate.x + 12, plate.y + 4))


def draw_robber(r):
    """A masked robber with a money bag, made from a few small boxes."""
    t = game["intro_time"]
    step = math.sin(t * 14 + r["x"])
    bob = abs(step) * 3                                  # bounces up and down while running
    swing = step * 3                                     # legs swing front and back
    draw_box(r["x"] - 3, r["y"] + swing, 0, 4, 4, 0, 9, (38, 38, 46))
    draw_box(r["x"] + 3, r["y"] - swing, 0, 4, 4, 0, 9, (38, 38, 46))
    draw_box(r["x"], r["y"], 0, 11, 8, 9 + bob, 13, (60, 60, 74))               # body
    draw_box(r["x"], r["y"], 0, 8, 8, 22 + bob, 8, (240, 200, 160))             # head
    draw_box(r["x"], r["y"], 0, 8.5, 8.5, 25 + bob, 3, (20, 20, 24))            # mask
    draw_box(r["x"], r["y"], 0, 9, 9, 30 + bob, 3, (200, 50, 50))               # beanie
    draw_box(r["x"] + 9, r["y"] + 1, 0, 8, 7, 7 + bob, 11, (70, 170, 90))       # money bag


# ---------------- coins, bullets and particles ----------------
def draw_coin(coin):
    """A gold coin that bobs up and down."""
    bob = 20 + 5 * math.sin(pygame.time.get_ticks() / 250 + coin["phase"])
    gx, gy = project(coin["x"], coin["y"], 0)
    cx, cy = project(coin["x"], coin["y"], bob)
    pygame.draw.ellipse(screen, (40, 42, 48), (gx - 8, gy - 3, 16, 7))      # shadow
    pygame.draw.circle(screen, (255, 205, 40), (cx, cy), 9)
    pygame.draw.circle(screen, (190, 140, 20), (cx, cy), 9, 2)
    pygame.draw.circle(screen, (255, 235, 140), (cx - 2, cy - 2), 3)
def get_sprite(kind, radius):
    """A small round picture for smoke / fire. It is made once, then reused."""
    key = (kind, radius)
    if key not in sprite_cache:
        color = {"smoke": (236, 236, 240), "dark": (52, 52, 58), "fire": (255, 156, 48)}[kind]
        picture = pygame.Surface((2 * radius, 2 * radius), pygame.SRCALPHA)
        pygame.draw.circle(picture, color + (255,), (radius, radius), radius)
        sprite_cache[key] = picture
    return sprite_cache[key]


def draw_particles():
    for p in particles:
        t = p["age"] / p["life"]                         # 0 = just born, 1 = about to disappear
        sx, sy = project(p["x"], p["y"], p["z"])
        if p["kind"] == "spark":
            tail = project(p["x"] - p["vx"] * 0.04, p["y"] - p["vy"] * 0.04, p["z"] - p["vz"] * 0.04)
            pygame.draw.line(screen, (255, int(235 - 120 * t), int(120 - 100 * t)), (sx, sy), tail, 2)
        else:
            grow = -0.3 if p["kind"] == "fire" else 1.6
            radius = max(2, int(p["size"] * (1 + grow * t)))
            picture = get_sprite(p["kind"], radius)
            picture.set_alpha(int(255 * (1 - t) * (0.9 if p["kind"] == "fire" else 0.55)))
            screen.blit(picture, (sx - radius, sy - radius))


def draw_bullets():
    for b in bullets:
        head = project(b["x"], b["y"], 14)
        tail = project(b["x"] - b["vx"] * 0.035, b["y"] - b["vy"] * 0.035, 14)
        pygame.draw.line(screen, (255, 150, 40), tail, head, 4)
        pygame.draw.line(screen, (255, 240, 170), tail, head, 2)


# ---------------- putting the picture together ----------------
def depth_of(thing):
    """The number we sort by: the first item of (depth, kind, thing)."""
    return thing[0]


def draw_world():
    """Draw everything in the right ORDER: far things first, near things last."""
    draw_ground()
    draw_skids()
    for coin in coins:
        draw_coin(coin)
    # collect everything that has height in one list...
    things = []
    for i, j in blocks_in_view(2000):
        for b in get_block(i, j):
            things.append(((b["x0"] + b["x1"] + b["y0"] + b["y1"]) / 2, "building", b))
    things.append((car["x"] + car["y"], "vehicle", car))
    for cop in cops:
        things.append((cop["x"] + cop["y"], "vehicle", cop))
    # >>> NEW IN CLASS 7
    if game["state"] == "intro":
        for r in robbers:
            if r["running"]:
                things.append((r["x"] + r["y"], "robber", r))
    # ...then sort it by x + y (small = far away = drawn first)
    things.sort(key=depth_of)
    for key, kind, thing in things:
        if kind == "building":
            draw_building(thing)
        # >>> NEW IN CLASS 7
        elif kind == "robber":
            draw_robber(thing)
        else:
            draw_vehicle(thing)
    draw_bullets()
    draw_particles()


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
    draw_text("CASH $" + str(game["cash"]), font, GREEN, WIDTH - 220, 48)
    for k in range(5):                                     # the wanted stars
        star_color = GOLD if k < stars() else (70, 70, 82)
        pygame.draw.circle(screen, star_color, (WIDTH // 2 - 100 + k * 50, 36), 17)
        pygame.draw.circle(screen, (40, 40, 50), (WIDTH // 2 - 100 + k * 50, 36), 17, 3)
    if game["state"] == "play":
        mx, my = pygame.mouse.get_pos()                    # the crosshair
        pygame.draw.circle(screen, RED, (mx, my), 14, 2)
        pygame.draw.line(screen, RED, (mx - 22, my), (mx - 8, my), 2)
        pygame.draw.line(screen, RED, (mx + 8, my), (mx + 22, my), 2)
        pygame.draw.line(screen, RED, (mx, my - 22), (mx, my - 8), 2)
        pygame.draw.line(screen, RED, (mx, my + 8), (mx, my + 22), 2)
    # >>> NEW IN CLASS 7
    kmh = int(abs(forward_speed(car)) * 0.25)
    draw_text(str(kmh) + " km/h", font, WHITE, 16, HEIGHT - 44)
    draw_minimap()
    # >>> NEW IN CLASS 7
    if game["state"] == "dead":
        draw_overlay([("BUSTED!", big_font, RED),
                      ("Score: " + str(score()) + "     Cops wrecked: " + str(game["kills"]), font, WHITE),
                      ("Best: " + str(game["best"]), font, WHITE),
                      ("Press SPACE to try again", font, GOLD),
                      ("Press C to choose a different car", small_font, GREY)])


# >>> NEW IN CLASS 7
def minimap_point(box, wx, wy):
    """Where a world position is on the little map."""
    dx, dy = wx - car["x"], wy - car["y"]
    return (box.centerx + (dx - dy) * 0.0354, box.centery + (dx + dy) * 0.0354)


def draw_minimap():
    box = pygame.Rect(WIDTH - 166, HEIGHT - 166, 150, 150)
    pygame.draw.rect(screen, (28, 32, 44), box, border_radius=8)
    screen.set_clip(box)                                    # nothing can be drawn outside the box
    first = math.floor((car["x"] - 2200) / BLOCK)
    for k in range(first, first + 7):
        pygame.draw.line(screen, (96, 102, 118), minimap_point(box, k * BLOCK, car["y"] - 3000),
                         minimap_point(box, k * BLOCK, car["y"] + 3000), 3)
    first = math.floor((car["y"] - 2200) / BLOCK)
    for k in range(first, first + 7):
        pygame.draw.line(screen, (96, 102, 118), minimap_point(box, car["x"] - 3000, k * BLOCK),
                         minimap_point(box, car["x"] + 3000, k * BLOCK), 3)
    for coin in coins:
        pygame.draw.circle(screen, (255, 205, 40), minimap_point(box, coin["x"], coin["y"]), 2)
    for cop in cops:
        if not cop["dead"]:
            color = RED if int(pygame.time.get_ticks() / 160) % 2 == 0 else (80, 130, 255)
            pygame.draw.circle(screen, color, minimap_point(box, cop["x"], cop["y"]), 3)
    pygame.draw.polygon(screen, GOLD, [(box.centerx, box.centery - 6), (box.centerx - 5, box.centery + 4),
                                       (box.centerx + 5, box.centery + 4)])
    screen.set_clip(None)
    pygame.draw.rect(screen, WHITE, box, 3, border_radius=8)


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
    game["time"] = 0.0                             # seconds since the run began
    game["distance"] = 0.0                         # how far the car has driven
    game["bonus"] = 0                              # extra score points
    skids.clear()
    cops.clear()
    coins.clear()
    game["cash"] = 0
    game["kills"] = 0
    game["spawn_time"] = 1.0                       # countdown to the next cop
    bullets.clear()
    particles.clear()
    game["fire_time"] = 0.0
    game["flash"] = 0.0
    # >>> NEW IN CLASS 7
    game["alarm"] = False
    game["cops_sent"] = False
    robbers.clear()


def start_game(with_cutscene):
    """Begin a run with the car chosen on the select screen."""
    game["car_type"] = CAR_ORDER[game["select"]]
    reset_game()
    if with_cutscene:
        begin_intro()
    else:
        finish_intro()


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
    # >>> NEW IN CLASS 7
    if game["state"] == "intro":
        target_x, target_y = 380, -135                 # during the cutscene: look at the bank
    follow = min(1.0, 5 * dt)
    camera["x"] += (target_x - camera["x"]) * follow
    camera["y"] += (target_y - camera["y"]) * follow


def everyone():
    """A list of all the vehicles that can crash: the player and the cops."""
    return [car] + cops


def stars():
    """The wanted level (1 to 5): it goes up as time passes and cops are wrecked."""
    return min(5, 1 + int((game["time"] + game["kills"] * 6) // 20))


def cop_steer(cop, dt):
    """Decide how much the cop should turn: -1 (left) ... +1 (right)."""
    # aim at where the player WILL be: position + velocity * 0.35
    aim_x = car["x"] + car["vx"] * 0.35
    aim_y = car["y"] + car["vy"] * 0.35
    # flankers aim to the side of the player first
    if cop["flank"] != 0 and math.hypot(aim_x - cop["x"], aim_y - cop["y"]) > 260:
        aim_x += -math.sin(car["angle"]) * cop["flank"]
        aim_y += math.cos(car["angle"]) * cop["flank"]
    wanted = math.atan2(aim_y - cop["y"], aim_x - cop["x"])    # the direction we want to go
    diff = angle_diff(wanted, cop["angle"])                    # how far we must turn
    cop["last_diff"] = diff
    if cop["reverse_time"] > 0:                                # backing up
        cop["reverse_time"] -= dt
        return cop["avoid_dir"]
    if cop["avoid_time"] > 0:                                  # turning away from a wall
        cop["avoid_time"] -= dt
        return cop["avoid_dir"]
    return clamp(diff * 2.5, -1.0, 1.0)


def spawn_cop():
    """Add a police car far away, driving toward the player."""
    point = random_road_point(1300, 1700)
    if point is None:
        return
    kind = "cruiser"
    swats = len([c for c in cops if c["kind"] == "swat" and not c["dead"]])
    if stars() >= 3 and swats < stars() - 2 and random.random() < 0.3:
        kind = "swat"
    angle = math.atan2(car["y"] - point[1], car["x"] - point[0])
    cop = make_vehicle(point[0], point[1], angle, kind)
    cop["vx"] = math.cos(angle) * 300
    cop["vy"] = math.sin(angle) * 300
    cop["flank"] = random.choice([-1, 0, 0, 1]) * random.uniform(60, 130)
    cop["speed_factor"] = random.uniform(0.9, 1.03)
    cops.append(cop)


def update_cops(dt):
    """Drive every police car."""
    cruise = cruise_speed()
    for cop in cops:
        cop["hit_flash"] = max(0.0, cop["hit_flash"] - dt)
        if cop["dead"]:                                        # a wreck rolls to a stop and burns
            drive(cop, dt, 0, 0, False)
            cop["burn_time"] += dt
            if random.random() < 0.5:
                emit_fire(cop["x"], cop["y"], 1)
            continue
        steer = cop_steer(cop, dt)
        target = (cruise * cop["speed_factor"] + stars() * 18) * cop["stats"]["speed"]
        if cop["reverse_time"] > 0:
            target = -230
        drive(cop, dt, steer, target, False)
        # stuck? If it is almost stopped for a whole second, back up for a moment
        if math.hypot(cop["vx"], cop["vy"]) < 45 and cop["reverse_time"] <= 0:
            cop["stuck_time"] += dt
            if cop["stuck_time"] > 1.0:
                cop["reverse_time"] = 0.8
                cop["stuck_time"] = 0.0
                cop["avoid_dir"] = random.choice([-1, 1])
        else:
            cop["stuck_time"] = 0.0
    # throw away cops that are very far away or burnt out (another list comprehension)
    cops[:] = [c for c in cops
               if math.hypot(c["x"] - car["x"], c["y"] - car["y"]) < 2600 and c["burn_time"] < 12]


def spawn_cops(dt):
    """Every so often, send a new cop (more cops when the wanted level is higher)."""
    game["spawn_time"] -= dt
    live = len([c for c in cops if not c["dead"]])
    if game["spawn_time"] <= 0 and live < 2 + 2 * stars():
        spawn_cop()
        game["spawn_time"] = 0.8


def update_coins():
    """Pick up coins that are close; keep about 10 coins on the roads."""
    for coin in coins[:]:                                      # [:] = loop over a COPY of the list
        dist = math.hypot(coin["x"] - car["x"], coin["y"] - car["y"])
        if dist < 50:
            coins.remove(coin)
            game["cash"] += 10
            game["bonus"] += 5
        elif dist > 2200:
            coins.remove(coin)
    if len(coins) < 10:
        point = random_road_point(500, 1500)
        if point is not None:
            coins.append({"x": point[0], "y": point[1], "phase": random.uniform(0, 6)})


def handle_wrecks():
    """Cops with no health left become burning wrecks (and give you points)."""
    for cop in cops:
        if cop["hp"] <= 0 and not cop["dead"]:
            cop["dead"] = True
            cop["hp"] = 0
            game["kills"] += 1
            game["bonus"] += 100 if cop["kind"] == "cruiser" else 250
            game["cash"] += 25 if cop["kind"] == "cruiser" else 60
            explode(cop["x"], cop["y"], 1.0)
def handle_collisions():
    """Crashes: cars against buildings (and cars against cars)."""
    for v in everyone():
        impact, hit_x, hit_y = collide_with_buildings(v)
        if impact > 120:
            v["hp"] -= impact * 0.03 * v["stats"]["armour"]
            impact_effects(hit_x, hit_y, impact, v is car)
        if impact > 60 and v is not car:                  # a cop hit a wall: turn away from it
            v["avoid_time"] = 0.6
            v["avoid_dir"] = 1 if v["last_diff"] >= 0 else -1
    # cars against cars: check every pair once
    vehicles = everyone()
    for i in range(len(vehicles)):
        for j in range(i + 1, len(vehicles)):
            a, b = vehicles[i], vehicles[j]
            if abs(a["x"] - b["x"]) > 80 or abs(a["y"] - b["y"]) > 80:
                continue                                   # too far apart to touch
            impact = collide_vehicles(a, b)
            if impact > 90:
                # the heavier the OTHER car, the more damage you take
                a["hp"] -= impact * 0.045 * b["stats"]["mass"] * a["stats"]["armour"]
                b["hp"] -= impact * 0.045 * a["stats"]["mass"] * b["stats"]["armour"]
                impact_effects((a["x"] + b["x"]) / 2, (a["y"] + b["y"]) / 2, impact, a is car or b is car)


# ---------------- shooting ----------------
def update_gun(dt, keys):
    """Aim at the mouse. Shoot when the mouse button (or F) is pressed."""
    mouse_x, mouse_y = pygame.mouse.get_pos()
    target_x, target_y = unproject(mouse_x, mouse_y)          # the spot on the ground under the mouse
    car["aim"] = math.atan2(target_y - car["y"], target_x - car["x"])
    game["fire_time"] -= dt
    if (pygame.mouse.get_pressed()[0] or keys[pygame.K_f]) and game["fire_time"] <= 0:
        shoot()
        game["fire_time"] = car["stats"]["fire_delay"]


def shoot():
    """Fire one bullet from the nose of the gun."""
    c, s = math.cos(car["aim"]), math.sin(car["aim"])
    x = car["x"] + c * (car["stats"]["radius"] + 8)
    y = car["y"] + s * (car["stats"]["radius"] + 8)
    bullets.append({"x": x, "y": y, "vx": c * BULLET_SPEED, "vy": s * BULLET_SPEED,
                    "life": BULLET_LIFE, "damage": car["stats"]["gun_damage"]})
    emit_sparks(x, y, 2)                                       # a little muzzle flash


def update_bullets(dt):
    """Move the bullets. They only hurt POLICE cars. Buildings stop them."""
    alive = []
    for b in bullets:
        hit = False
        for step in range(2):                  # two small steps, so fast bullets cannot jump over things
            b["x"] += b["vx"] * dt / 2
            b["y"] += b["vy"] * dt / 2
            for cop in cops:                   # 1) did it hit a police car?
                if cop["dead"]:
                    continue
                if math.hypot(cop["x"] - b["x"], cop["y"] - b["y"]) < cop["stats"]["radius"] + 4:
                    cop["hp"] -= b["damage"]
                    cop["hit_flash"] = 0.08
                    emit_sparks(b["x"], b["y"], 6)
                    hit = True
                    break
            if hit:
                break
            i = math.floor((b["x"] - HALF_R) / BLOCK)       # 2) did it hit a building?
            j = math.floor((b["y"] - HALF_R) / BLOCK)
            for building in get_block(i, j):
                if (building["x0"] <= b["x"] <= building["x1"]
                        and building["y0"] <= b["y"] <= building["y1"]):
                    bullet_smoke(b["x"], b["y"])
                    hit = True
                    break
            if hit:
                break
        b["life"] -= dt
        if not hit and b["life"] > 0:
            alive.append(b)
    bullets[:] = alive


# ---------------- smoke, sparks and fire ----------------
def add_particle(kind, x, y, z, vx, vy, vz, life, size):
    """Make one particle (a tiny thing that moves for a short time, then disappears)."""
    if len(particles) > 380:
        del particles[:40]
    particles.append({"kind": kind, "x": x, "y": y, "z": z, "vx": vx, "vy": vy, "vz": vz,
                      "age": 0.0, "life": life, "size": size})


def emit_sparks(x, y, count):
    for k in range(int(count)):
        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(120, 420)
        add_particle("spark", x, y, 10, math.cos(angle) * speed, math.sin(angle) * speed,
                     random.uniform(100, 320), random.uniform(0.25, 0.55), 2)


def emit_fire(x, y, count):
    for k in range(count):
        add_particle("fire", x + random.uniform(-14, 14), y + random.uniform(-14, 14), 12,
                     random.uniform(-15, 15), random.uniform(-15, 15),
                     random.uniform(70, 130), random.uniform(0.35, 0.6), 9)
        add_particle("dark", x + random.uniform(-10, 10), y + random.uniform(-10, 10), 18,
                     random.uniform(-25, 25), random.uniform(-25, 25),
                     random.uniform(50, 100), random.uniform(1.0, 1.7), 9)


def explode(x, y, size):
    emit_fire(x, y, int(10 * size))
    emit_sparks(x, y, 18 * size)


def bullet_smoke(x, y):
    """A bullet hit a building: grey puffs rise up, plus some sparks."""
    for k in range(6):
        add_particle("smoke", x + random.uniform(-6, 6), y + random.uniform(-6, 6),
                     random.uniform(8, 30), random.uniform(-20, 20), random.uniform(-20, 20),
                     random.uniform(30, 70), random.uniform(0.7, 1.1), random.randint(5, 8))
    emit_sparks(x, y, 5)


def impact_effects(x, y, impact, player_involved):
    """Sparks when cars crash. The screen flashes red when the player is hit."""
    emit_sparks(x, y, min(16, impact / 28))
    if player_involved:
        game["flash"] = 0.25


def update_particles(dt):
    for p in particles:
        p["x"] += p["vx"] * dt
        p["y"] += p["vy"] * dt
        p["z"] += p["vz"] * dt
        p["age"] += dt
        if p["kind"] == "spark":
            p["vz"] -= 700 * dt                      # gravity pulls sparks down...
            if p["z"] < 0:                           # ...and they bounce on the ground
                p["z"] = 0
                p["vz"] = -p["vz"] * 0.3
    particles[:] = [p for p in particles if p["age"] < p["life"]]
    game["flash"] = max(0.0, game["flash"] - dt)


# >>> NEW IN CLASS 7
# ---------------- the bank cutscene ----------------
def begin_intro():
    """Set up the cutscene: the crew runs out of the bank and into the car."""
    game["state"] = "intro"
    game["intro_time"] = 0.0
    car["vx"] = car["vy"] = 0.0                    # the getaway car is parked
    camera["x"], camera["y"] = 380.0, -135.0
    for x, start in ((358, 0.3), (380, 0.9), (402, 1.5)):
        robbers.append({"x": x, "y": -146.0, "start": start, "running": False})


def update_intro(dt):
    """The cutscene is a TIMELINE: when the timer passes a number, something happens."""
    game["intro_time"] += dt
    t = game["intro_time"]
    if t >= 1.0:
        game["alarm"] = True                       # the bank alarm starts flashing
    for r in robbers:                              # each robber runs to the car in 1.1 seconds
        k = (t - r["start"]) / 1.1
        r["running"] = 0 <= k < 1
        r["y"] = lerp(-146.0, -72.0, clamp(k, 0, 1))
    if t >= 1.8 and not game["cops_sent"]:         # two police cars show up
        game["cops_sent"] = True
        for x, y in ((car["x"] + 1000, -97), (car["x"] + 1160, -30)):
            cop = make_vehicle(x, y, math.pi, "cruiser")
            cop["vx"] = -300.0
            cops.append(cop)
    for cop in cops:
        drive(cop, dt, cop_steer(cop, dt), 200, False)
    if t >= INTRO_LENGTH:
        finish_intro()


def finish_intro():
    """End (or skip) the cutscene and start the real chase."""
    car["vx"] = math.cos(car["angle"]) * 0.6 * CRUISE_SPEED     # the car roars away
    car["vy"] = math.sin(car["angle"]) * 0.6 * CRUISE_SPEED
    robbers.clear()
    game["alarm"] = True
    game["state"] = "play"


def draw_intro_overlay():
    """Red alarm light, black cinema bars and captions."""
    t = game["intro_time"]
    if t >= 1.0:
        glow = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        glow.fill((255, 30, 30, int(20 + 35 * (0.5 + 0.5 * math.sin(t * 9)))))
        screen.blit(glow, (0, 0))
    pygame.draw.rect(screen, (0, 0, 0), (0, 0, WIDTH, 64))
    pygame.draw.rect(screen, (0, 0, 0), (0, HEIGHT - 96, WIDTH, 96))
    draw_text("FIRST CITY BANK  -  11:58 PM", small_font, GOLD, WIDTH // 2, 32, center=True)
    caption, color = "The crew sprints out of the bank with the loot...", WHITE
    if t >= 1.8:
        caption, color = "ALARM! The police are on their way!", RED
    if t >= 3.4:
        caption, color = "Everybody in! Hit the gas!", WHITE
    if t >= 4.8:
        caption, color = "GO!  GO!  GO!", GREEN
    draw_text(caption, font, color, WIDTH // 2, HEIGHT - 60, center=True)
    draw_text("SPACE  skip", small_font, GREY, WIDTH - 110, HEIGHT - 24, center=True)


# ---------------- menu, story and car select ----------------
def draw_menu():
    draw_overlay([("ESCAPE ROAD", big_font, GOLD),
                  ("THE GREAT BANK HEIST", font, RED),
                  ("You just robbed a bank. Now outrun the police!", font, WHITE),
                  ("A / D steer    SPACE handbrake drift    S brake", small_font, GREY),
                  ("MOUSE aim    CLICK or F shoot the police cars", small_font, GREY),
                  ("Press SPACE to start", font, GREEN)])


def draw_story():
    """The story: the letters are typed on the screen one by one."""
    screen.fill((10, 12, 20))
    draw_text("THE GREAT BANK HEIST", big_font, GOLD, WIDTH // 2, 70, center=True)
    letters_left = int(game["story_time"] * 40)           # how many letters we may show now
    y = 160
    for text, color in STORY:
        shown = text[:max(0, letters_left)]
        letters_left -= len(text)
        if shown:
            full_width = font.size(text)[0]               # use the FULL width, so the line does not wobble
            draw_text(shown, font, color, (WIDTH - full_width) // 2, y)
        y += 40
    if game["story_time"] * 40 >= STORY_LETTERS and int(pygame.time.get_ticks() / 500) % 2 == 0:
        draw_text("Press SPACE to continue", font, GREEN, WIDTH // 2, 620, center=True)


def car_stats(stats):
    """The 5 bars on the car select screen: (name, how full 0 to 1, colour)."""
    damage_per_second = stats["gun_damage"] / stats["fire_delay"]
    handling = ((stats["turn"] - 1.8) / 1.8) * 0.6 + ((stats["grip"] - 4.5) / 4.5) * 0.4
    return [("SPEED", (stats["speed"] - 0.8) / 0.4, (90, 200, 255)),
            ("HEALTH", stats["hp"] / 200, GREEN),
            ("HANDLING", handling, GOLD),
            ("WEIGHT", stats["mass"] / 2.5, (200, 150, 255)),
            ("FIREPOWER", (damage_per_second - 25) / 45, RED)]


def draw_select():
    """Choose your car: it spins on a turntable and its stats are shown as bars."""
    dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    dim.fill((0, 0, 0, 238))
    screen.blit(dim, (0, 0))
    draw_text("CHOOSE YOUR CAR", big_font, GOLD, WIDTH // 2, 60, center=True)
    kind = CAR_ORDER[game["select"]]
    stats = CAR_TYPES[kind]

    # the spinning car: we borrow the camera for a moment, then give it back
    saved = dict(camera)                                  # a copy of the camera dictionary
    camera.update({"x": 0.0, "y": 0.0, "zoom": 4.0, "shift_x": -240, "shift_y": -30})
    pygame.draw.ellipse(screen, (40, 44, 62), (110, 270, 300, 100))
    preview = make_vehicle(0, 0, pygame.time.get_ticks() / 1100, kind)
    preview["aim"] = preview["angle"]
    draw_vehicle(preview)
    camera.update(saved)

    # the name and the stat bars
    draw_text(stats["name"], font, WHITE, 520, 140)
    draw_text(stats["desc"], small_font, GREY, 520, 176)
    y = 220
    for label, fraction, color in car_stats(stats):
        draw_text(label, small_font, WHITE, 520, y)
        draw_bar(680, y - 4, 250, 26, max(0.06, fraction), color)
        y += 44
    draw_text("HP " + str(stats["hp"]) + "   Gun: " + str(stats["gun_damage"]) + " damage",
              small_font, GOLD, 520, y + 10)

    # the four car cards
    for k, card_kind in enumerate(CAR_ORDER):
        card = pygame.Rect(70 + k * 220, 500, 200, 90)
        chosen = k == game["select"]
        pygame.draw.rect(screen, DARK, card, border_radius=8)
        pygame.draw.rect(screen, GOLD if chosen else GREY, card, 4 if chosen else 2, border_radius=8)
        pygame.draw.rect(screen, CAR_TYPES[card_kind]["color"], (card.x + 14, card.y + 14, 60, 34),
                         border_radius=6)
        draw_text(str(k + 1), small_font, GOLD if chosen else GREY, card.right - 24, card.y + 10)
        draw_text(CAR_TYPES[card_kind]["name"], small_font, WHITE if chosen else GREY, card.x + 14, card.y + 58)
    draw_text("LEFT / RIGHT or 1-4: choose        SPACE: start", small_font, GREEN, WIDTH // 2, 640, center=True)


def update_play(dt, keys):
    """One step of the real game."""
    game["time"] += dt
    update_player(dt, keys)
    update_cops(dt)
    spawn_cops(dt)
    update_coins()
    update_gun(dt, keys)
    update_bullets(dt)
    handle_collisions()
    handle_wrecks()
    for v in everyone():
        add_tire_marks(v)
    if car["hp"] <= 0:                                   # game over!
        game["state"] = "dead"
        game["best"] = max(game["best"], score())
        explode(car["x"], car["y"], 1.6)
        # >>> NEW IN CLASS 7
        save_best(game["best"])


def update(dt, keys):
    """Everything that changes in one frame."""
    if game["state"] == "play":
        update_play(dt, keys)
    # >>> NEW IN CLASS 7
    elif game["state"] == "intro":
        update_intro(dt)
    elif game["state"] == "story":
        game["story_time"] += dt
    update_skids(dt)
    update_particles(dt)
    update_camera(dt)


def draw():
    """Draw one picture of the game."""
    draw_world()
    if game["flash"] > 0:                                # the screen flashes red when you crash
        tint = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        tint.fill((255, 40, 40, 40))
        screen.blit(tint, (0, 0))
    # >>> NEW IN CLASS 7
    if game["state"] == "menu":
        draw_menu()
    elif game["state"] == "story":
        draw_story()
    elif game["state"] == "select":
        draw_select()
    elif game["state"] == "intro":
        draw_intro_overlay()
    else:
        draw_hud()
    pygame.display.flip()                                # show the finished picture


# ======================================================================
# 10. EVENTS AND THE MAIN LOOP
# ======================================================================
# >>> NEW IN CLASS 7
def handle_events():
    """Look at what the player did. Returns False when the game should stop."""
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return False
            go = event.key in (pygame.K_SPACE, pygame.K_RETURN)
            state = game["state"]
            if state == "menu" and go:
                game["state"] = "story"
                game["story_time"] = 0.0
            elif state == "story" and go:
                if game["story_time"] * 40 < STORY_LETTERS:
                    game["story_time"] = 1000.0          # show the whole story at once
                else:
                    game["state"] = "select"
            elif state == "select":
                if event.key in (pygame.K_LEFT, pygame.K_a):
                    game["select"] = (game["select"] - 1) % len(CAR_ORDER)
                elif event.key in (pygame.K_RIGHT, pygame.K_d):
                    game["select"] = (game["select"] + 1) % len(CAR_ORDER)
                elif pygame.K_1 <= event.key < pygame.K_1 + len(CAR_ORDER):
                    game["select"] = event.key - pygame.K_1
                elif go:
                    start_game(True)                     # start WITH the bank cutscene
            elif state == "intro" and go:
                finish_intro()                           # skip the cutscene
            elif state == "dead":
                if event.key == pygame.K_SPACE:
                    start_game(False)                    # try again, straight into the chase
                elif event.key == pygame.K_c:
                    game["state"] = "select"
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



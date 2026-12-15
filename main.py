"""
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
"""
import asyncio
import math
import random
import sys

import pygame

# ----------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------
WIDTH, HEIGHT = 1200, 1000
FPS = 60

# City layout (top-down world units)
BLOCK = 760               # distance between road centre-lines
ROAD_W = 260              # road width
HALF_R = ROAD_W // 2
LOT = BLOCK - ROAD_W      # size of one building lot
SIDEWALK = 16
DASH_STEP = BLOCK // 8   # spacing of the dashed centre line

# Isometric projection
ZOOM = 0.55
ISO_X = 0.70 * ZOOM
ISO_Y = 0.35 * ZOOM
ISO_Z = 0.90 * ZOOM

# Driving
BASE_SPEED = 560
MAX_CRUISE = 880
SPEED_RAMP = 3.0          # extra speed per second survived
ACCEL = 520
BRAKE = 950

# Colours
ROAD_COL = (62, 65, 72)
SIDEWALK_COL = (205, 210, 205)
GRASS_COL = (138, 196, 92)
DASH_COL = (235, 235, 240)
WINDOW_COL = (58, 78, 108)
YELLOW_LINE = (232, 188, 40)
WHITE = (255, 255, 255)
WHITE_LINE = (232,232,232)
BUILDING_COLORS = [
    (196, 78, 78), (150, 205, 232), (232, 226, 200),
    (120, 150, 196), (210, 150, 90), (170, 120, 170),
]
CIV_COLORS = [
    (200, 60, 60), (60, 110, 200), (232, 232, 232), (44, 44, 50),
    (90, 160, 100), (230, 150, 50), (160, 160, 172),
]
# Car "models": size, weight, health and colours
MODELS = {
    "player":  dict(kind="player", len=66, wid=34, h=11, cab=30, cabh=10, rad=27,
                    mass=1.0, hp=100, dmg=0.8, body=(240, 196, 50),
                    glass=(44, 58, 86), turn=2.8, grip=7.0, speed=1.0),
    "cruiser": dict(kind="cop", len=66, wid=34, h=11, cab=30, cabh=10, rad=27,
                    mass=1.0, hp=45, dmg=1.0, body=(236, 238, 244),
                    glass=(30, 40, 76), turn=2.5, grip=6.5, speed=1.0),
    "swat":    dict(kind="cop", len=90, wid=46, h=18, cab=42, cabh=14, rad=38,
                    mass=2.4, hp=150, dmg=0.6, body=(38, 40, 48),
                    glass=(70, 82, 100), turn=1.9, grip=5.0, speed=0.82),
    "civ":     dict(kind="civ", len=64, wid=34, h=11, cab=30, cabh=10, rad=27,
                    mass=1.0, hp=60, dmg=1.2, body=(200, 60, 60),
                    glass=(52, 66, 92), turn=2.4, grip=7.0, speed=1.0),
}

# ----------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------
#Linear Interpolation. It is used when drawing windows on buildings. It calculates positions along the edges of the building.
def lerp(a, b, t):
    return a + (b - a) * t


def shade(color, f):
    return (min(255, int(color[0] * f)),
            min(255, int(color[1] * f)),
            min(255, int(color[2] * f)))


def on_road(x, y):
    """True if (x, y) is on a road or intersection (not inside a lot)."""
    mx = (x - HALF_R) % BLOCK
    my = (y - HALF_R) % BLOCK
    return not (mx < LOT and my < LOT)


def star_points(cx, cy, r):
    pts = []
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5
        rad = r if k % 2 == 0 else r * 0.45
        pts.append((cx + math.cos(a) * rad, cy + math.sin(a) * rad))
    return pts


# ----------------------------------------------------------------------
# Camera + isometric projection
# ----------------------------------------------------------------------
class Camera:
    def __init__(self, x, y):
        self.x, self.y = x, y

    def project(self, x, y, z=0.0):
        """World (x, y, height) -> screen pixel (sx, sy)."""
        sx = (x - y - (self.x - self.y)) * ISO_X + WIDTH / 2
        sy = (x + y - (self.x + self.y)) * ISO_Y - z * ISO_Z + HEIGHT / 2
        return int(sx), int(sy)


def draw_quad(surf, cam, color, x0, y0, x1, y1):
    """A flat rectangle lying on the ground."""
    pygame.draw.polygon(surf, color, [
        cam.project(x0, y0), cam.project(x1, y0),
        cam.project(x1, y1), cam.project(x0, y1),
    ])


def draw_box(surf, cam, cx, cy, ang, length, width, z0, h, color, windows=False):
    """
    Draw a rotated 3D box. Only the faces turned toward the viewer are
    drawn (their outward normal points toward +x/+y), then the top face.
    """
    c, s = math.cos(ang), math.sin(ang)
    hl, hw = length / 2, width / 2
    pts = [(cx + lx * c - ly * s, cy + lx * s + ly * c)
           for lx, ly in ((hl, hw), (hl, -hw), (-hl, -hw), (-hl, hw))]

    for i in range(4):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % 4]
        ex, ey = x2 - x1, y2 - y1
        nl = math.hypot(ex, ey)
        nx, ny = ey / nl, -ex / nl
        if nx * ((x1 + x2) / 2 - cx) + ny * ((y1 + y2) / 2 - cy) < 0:
            nx, ny = -nx, -ny                    # make normal point outward
        if nx + ny <= 0.05:
            continue                             # face points away from us
        f = 0.55 + 0.25 * max(0, nx) + 0.15 * max(0, ny)
        pygame.draw.polygon(surf, shade(color, f), [
            cam.project(x1, y1, z0), cam.project(x2, y2, z0),
            cam.project(x2, y2, z0 + h), cam.project(x1, y1, z0 + h),
        ])
        if windows:
            z = z0 + 28
            wc = shade(WINDOW_COL, f * 1.1)
            ax, ay = lerp(x1, x2, 0.1), lerp(y1, y2, 0.1)
            bx, by = lerp(x1, x2, 0.9), lerp(y1, y2, 0.9)
            while z + 26 < z0 + h - 12:
                pygame.draw.polygon(surf, wc, [
                    cam.project(ax, ay, z), cam.project(bx, by, z),
                    cam.project(bx, by, z + 24), cam.project(ax, ay, z + 24),
                ])
                z += 52

    pygame.draw.polygon(surf, shade(color, 1.08),
                        [cam.project(x, y, z0 + h) for x, y in pts])


# ----------------------------------------------------------------------
# World objects
# ----------------------------------------------------------------------
class Building:
    __slots__ = ("x0", "y0", "x1", "y1", "h", "color", "key", "ac", "kind")

    def __init__(self, x0, y0, x1, y1, h, color, ac, kind="building"):
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1
        self.h, self.color, self.ac, self.kind = h, color, ac, kind
        self.key = (x0 + x1 + y0 + y1) / 2     # depth-sort key (x + y of centre)


class Car:
    def __init__(self, x, y, ang, kind):
        self.x, self.y, self.ang = x, y, ang
        self.kind = kind                      # "player" or "cop"
        self.radius = 26
        self.hp = 100.0 if kind == "player" else 40.0
        spd = 0.6 * BASE_SPEED if kind == "player" else 300
        self.vx, self.vy = math.cos(ang) * spd, math.sin(ang) * spd
        self.last_skid = None
        self.avoid_t = 0.0
        self.avoid_dir = 1
        self.last_diff = 0.0
        self.speed_factor = random.uniform(0.88, 1.02)

    @property
    def speed(self):
        return math.hypot(self.vx, self.vy)

    def physics(self, dt, steer, target_speed, grip, turn_rate):
        """
        Arcade driving: the car turns, and its velocity slowly 'catches up'
        with where the nose is pointing. Low grip = sliding/drifting.
        """
        self.ang += steer * turn_rate * min(1.0, self.speed / 180.0) * dt
        k = min(1.0, grip * dt)
        self.vx += (math.cos(self.ang) * target_speed - self.vx) * k
        self.vy += (math.sin(self.ang) * target_speed - self.vy) * k
        self.x += self.vx * dt
        self.y += self.vy * dt

    def cop_steer(self, dt, player):
        """Aim at where the player WILL be; dodge sideways after hitting a wall."""
        tx = player.x + player.vx * 0.35
        ty = player.y + player.vy * 0.35
        desired = math.atan2(ty - self.y, tx - self.x)
        diff = (desired - self.ang + math.pi) % (2 * math.pi) - math.pi
        self.last_diff = diff
        if self.avoid_t > 0:
            self.avoid_t -= dt
            return self.avoid_dir
        return max(-1.0, min(1.0, diff * 2.5))


def car_collide(a, b):
    """Circle vs circle. Pushes the cars apart and returns the impact speed."""
    dx, dy = b.x - a.x, b.y - a.y
    d = math.hypot(dx, dy)
    min_d = a.radius + b.radius
    if d >= min_d or d < 1e-4:
        return 0.0
    nx, ny = dx / d, dy / d
    push = (min_d - d) / 2
    a.x -= nx * push
    a.y -= ny * push
    b.x += nx * push
    b.y += ny * push
    rel = (b.vx - a.vx) * nx + (b.vy - a.vy) * ny
    if rel >= 0:
        return 0.0
    j = -(1 + 0.7) * rel / 2                  # equal-mass bounce
    a.vx -= j * nx
    a.vy -= j * ny
    b.vx += j * nx
    b.vy += j * ny
    return -rel


# ----------------------------------------------------------------------
# The game
# ----------------------------------------------------------------------
class Game:
    def __init__(self):
        mono = "couriernew,courier,monospace"
        self.font = pygame.font.SysFont(mono, 24, bold=True)
        self.small = pygame.font.SysFont(mono, 18, bold=True)
        self.big = pygame.font.SysFont(mono, 64, bold=True)
        self.shadow = pygame.Surface((70, 38), pygame.SRCALPHA)
        pygame.draw.ellipse(self.shadow, (0, 0, 0, 70), self.shadow.get_rect())
        self.flash_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self.flash_surf.fill((255, 40, 40, 40))
        self.dim_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self.dim_surf.fill((0, 0, 0, 150))
        self.cells = {}
        self.best = 0
        self.reset()

    def reset(self):
        self.player = Car(380, 0, math.pi, "player")
        self.cam = Camera(380, 0)
        self.cops, self.coins, self.skids, self.puffs = [], [], [], []
        self.time = self.dist = 0.0
        self.bonus = self.cash = self.kills = 0
        self.alive = True
        self.dead_t = 0.0
        self.spawn_t = 1.0
        self.flash = 0.0

    # ---------------- city generation ----------------
    def get_cell(self, i, j):
        cell = self.cells.get((i, j))
        if cell is None:
            rnd = random.Random((i * 73856093) ^ (j * 19349663) ^ 0x9E3779B9)
            half = LOT / 2
            bx, by = i * BLOCK + HALF_R, j * BLOCK + HALF_R
            cell = []
            for a in range(2):
                for b in range(2):
                    cut_w = rnd.randint(0, 36)
                    cut_d = rnd.randint(0, 36)
                    w, d = half - 44 - cut_w, half - 44 - cut_d
                    x0 = bx + a * half + 22 + rnd.randint(0, cut_w)
                    y0 = by + b * half + 22 + rnd.randint(0, cut_d)
                    if rnd.random() < 0.35:
                        # empty plot: a couple of trees you can drive past
                        for _ in range(rnd.randint(1, 3)):
                            tx = x0 + rnd.uniform(20, max(21, w - 20))
                            ty = y0 + rnd.uniform(20, max(21, d - 20))
                            cell.append(Building(tx - 17, ty - 17, tx + 17, ty + 17,
                                                 55, (70, 150, 70), (0.5, 0.5), "tree"))
                        continue
                    r = rnd.random()
                    h = (rnd.randint(40, 80) if r < 0.5
                         else rnd.randint(80, 140) if r < 0.85
                         else rnd.randint(140, 210))
                    cell.append(Building(
                        x0, y0, x0 + w, y0 + d, h,
                        rnd.choice(BUILDING_COLORS),
                        (rnd.uniform(0.3, 0.7), rnd.uniform(0.3, 0.7)),
                    ))
            self.cells[(i, j)] = cell
        return cell

    def collide_buildings(self, car):
        """Push a car out of any building it overlaps. Returns the impact speed."""
        hit = 0.0
        ci = math.floor((car.x - HALF_R) / BLOCK)
        cj = math.floor((car.y - HALF_R) / BLOCK)
        r = car.radius
        for i in (ci, ci + 1):
            for j in (cj, cj + 1):
                for b in self.get_cell(i, j):
                    if b.kind != "building":
                        continue
                    qx = max(b.x0, min(car.x, b.x1))
                    qy = max(b.y0, min(car.y, b.y1))
                    dx, dy = car.x - qx, car.y - qy
                    d2 = dx * dx + dy * dy
                    if d2 >= r * r:
                        continue
                    if d2 > 1e-6:
                        d = math.sqrt(d2)
                        nx, ny, push = dx / d, dy / d, r - d
                    else:                      # centre is inside the box
                        opts = [(car.x - b.x0, -1, 0), (b.x1 - car.x, 1, 0),
                                (car.y - b.y0, 0, -1), (b.y1 - car.y, 0, 1)]
                        pen, nx, ny = min(opts)
                        push = pen + r
                    car.x += nx * push
                    car.y += ny * push
                    vn = car.vx * nx + car.vy * ny
                    if vn < 0:
                        hit = max(hit, -vn)
                        car.vx -= 1.3 * vn * nx
                        car.vy -= 1.3 * vn * ny
        return hit

    # ---------------- spawning helpers ----------------
    def random_road_point(self, rmin, rmax):
        p = self.player
        for _ in range(20):
            a = random.uniform(0, math.tau)
            d = random.uniform(rmin, rmax)
            x, y = p.x + math.cos(a) * d, p.y + math.sin(a) * d
            if on_road(x, y):
                return x, y
        return None

    def add_puffs(self, x, y, n):
        for _ in range(n):
            self.puffs.append([x + random.uniform(-15, 15),
                               y + random.uniform(-15, 15),
                               random.uniform(10, 25),
                               random.uniform(30, 70), 0.0])

    @property
    def stars(self):
        return min(5, 1 + int(self.time // 20))

    # ---------------- update ----------------
    def update(self, dt, keys):
        p = self.player
        cam = self.cam

        if self.alive:
            self.time += dt
            steer = (int(bool(keys[pygame.K_d] or keys[pygame.K_RIGHT]))
                     - int(bool(keys[pygame.K_a] or keys[pygame.K_LEFT])))
            brake = bool(keys[pygame.K_SPACE])
            cruise = min(MAX_CRUISE, BASE_SPEED + self.time * SPEED_RAMP)
            p.physics(dt, steer,
                      cruise * (0.65 if brake else 1.0),
                      1.5 if brake else 5.5,
                      2.7 * (1.3 if brake else 1.0))
            self.dist += p.speed * dt

            # --- cops ---
            for c in self.cops:
                steer = c.cop_steer(dt, p)
                c.physics(dt, steer,
                          cruise * c.speed_factor + self.stars * 20,
                          4.5, 2.3)

            # --- collisions with buildings ---
            hit = self.collide_buildings(p)
            if hit > 150:
                p.hp -= hit * 0.03
                self.flash = 0.25
                self.add_puffs(p.x, p.y, 3)
            for c in self.cops:
                if self.collide_buildings(c) > 60:
                    c.avoid_t = 0.6
                    c.avoid_dir = 1 if c.last_diff >= 0 else -1

            # --- car vs car ---
            for c in self.cops:
                impact = car_collide(p, c)
                if impact > 120:
                    p.hp -= impact * 0.04
                    c.hp -= impact * 0.08
                    self.flash = 0.25
                    self.add_puffs((p.x + c.x) / 2, (p.y + c.y) / 2, 4)
            for i in range(len(self.cops)):
                for j in range(i + 1, len(self.cops)):
                    car_collide(self.cops[i], self.cops[j])

            # --- wrecked / far-away cops ---
            alive = []
            for c in self.cops:
                if c.hp <= 0:
                    self.kills += 1
                    self.bonus += 100
                    self.cash += 25
                    self.add_puffs(c.x, c.y, 12)
                elif math.hypot(c.x - p.x, c.y - p.y) < 2400:
                    alive.append(c)
            self.cops = alive

            # --- spawn cops: more stars = more cops ---
            self.spawn_t -= dt
            if self.spawn_t <= 0 and len(self.cops) < 2 + 2 * self.stars:
                pos = self.random_road_point(1300, 1700)
                if pos:
                    ang = math.atan2(p.y - pos[1], p.x - pos[0])
                    self.cops.append(Car(pos[0], pos[1], ang, "cop"))
                self.spawn_t = 0.8

            # --- cash pickups ---
            for co in self.coins[:]:
                if math.hypot(co[0] - p.x, co[1] - p.y) < 50:
                    self.coins.remove(co)
                    self.cash += 10
                    self.bonus += 5
                elif math.hypot(co[0] - p.x, co[1] - p.y) > 2200:
                    self.coins.remove(co)
            if len(self.coins) < 10:
                pos = self.random_road_point(500, 1500)
                if pos:
                    self.coins.append([pos[0], pos[1], random.uniform(0, 6)])

            # --- skid marks ---
            for car in [p] + self.cops:
                self.emit_skid(car)

            # --- game over ---
            if p.hp <= 0:
                self.alive = False
                self.best = max(self.best, self.score)
                self.add_puffs(p.x, p.y, 16)
        else:
            self.dead_t += dt

        # --- ageing effects (always) ---
        for s in self.skids:
            s[4] -= dt
        self.skids = [s for s in self.skids if s[4] > 0]
        if len(self.skids) > 700:
            del self.skids[:150]
        for pf in self.puffs:
            pf[2] += pf[3] * dt
            pf[4] += dt
        self.puffs = [pf for pf in self.puffs if pf[4] < 1.0]
        self.flash = max(0.0, self.flash - dt)

        # --- camera follows the player (with a little look-ahead) ---
        tx, ty = p.x + p.vx * 0.30, p.y + p.vy * 0.30
        k = min(1.0, 5 * dt)
        cam.x += (tx - cam.x) * k
        cam.y += (ty - cam.y) * k

    @property
    def score(self):
        return int(self.dist / 25) + self.bonus

    def emit_skid(self, car):
        fx, fy = math.cos(car.ang), math.sin(car.ang)
        rx, ry = -fy, fx
        lateral = car.vx * rx + car.vy * ry
        if abs(lateral) > 130 and car.speed > 180:
            wheels = [(car.x - fx * 22 + rx * side * 14,
                       car.y - fy * 22 + ry * side * 14) for side in (-1, 1)]
            if car.last_skid:
                for a, b in zip(car.last_skid, wheels):
                    self.skids.append([a[0], a[1], b[0], b[1], 6.0])
            car.last_skid = wheels
        else:
            car.last_skid = None

    # ---------------- drawing ----------------
    def draw(self, surf):
        cam = self.cam
        i0 = math.floor((cam.x - 2000) / BLOCK)
        i1 = math.floor((cam.x + 2000) / BLOCK)
        j0 = math.floor((cam.y - 2000) / BLOCK)
        j1 = math.floor((cam.y + 2000) / BLOCK)

        # 1) ground: roads are the background, lots are drawn on top
        surf.fill(ROAD_COL)
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                x0, y0 = i * BLOCK + HALF_R, j * BLOCK + HALF_R
                draw_quad(surf, cam, SIDEWALK_COL, x0, y0, x0 + LOT, y0 + LOT)
                draw_quad(surf, cam, GRASS_COL, x0 + SIDEWALK, y0 + SIDEWALK,
                          x0 + LOT - SIDEWALK, y0 + LOT - SIDEWALK)

        # 2) dashed centre lines (skipping the intersections)
        a0 = (int(cam.x - 2000) // DASH_STEP) * DASH_STEP + 20
        for k in range(i0, i1 + 2):
            for t in range(a0, int(cam.x + 2000), DASH_STEP):
                m = t % BLOCK
                if HALF_R + 10 <= m and m + 45 <= BLOCK - HALF_R - 10:
                    pygame.draw.line(surf, DASH_COL,
                                     cam.project(t, k * BLOCK),
                                     cam.project(t + 45, k * BLOCK), 3)
        b0 = (int(cam.y - 2000) // DASH_STEP) * DASH_STEP + 20
        for k in range(j0, j1 + 2):
            for t in range(b0, int(cam.y + 2000), DASH_STEP):
                m = t % BLOCK
                if HALF_R + 10 <= m and m + 45 <= BLOCK - HALF_R - 10:
                    pygame.draw.line(surf, DASH_COL,
                                     cam.project(k * BLOCK, t),
                                     cam.project(k * BLOCK, t + 45), 3)

        # 3) skid marks
        for s in self.skids:
            pygame.draw.line(surf, (34, 36, 40),
                             cam.project(s[0], s[1]), cam.project(s[2], s[3]), 3)

        # 4) cash coins
        for co in self.coins:
            bob = 20 + 5 * math.sin(self.time * 4 + co[2])
            gx, gy = cam.project(co[0], co[1], 0)
            cx, cy = cam.project(co[0], co[1], bob)
            pygame.draw.ellipse(surf, (40, 42, 48), (gx - 8, gy - 3, 16, 7))
            pygame.draw.circle(surf, (255, 205, 40), (cx, cy), 9)
            pygame.draw.circle(surf, (190, 140, 20), (cx, cy), 9, 2)

        # 5) buildings + cars, sorted back-to-front (painter's algorithm)
        items = []
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                for b in self.get_cell(i, j):
                    sx, sy = cam.project((b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2)
                    if (-150 < sx < WIDTH + 150 and sy > -100
                            and sy - b.h * ISO_Z < HEIGHT + 50):
                        items.append((b.key, 0, b))
        for c in [self.player] + self.cops:
            items.append((c.x + c.y, 1, c))
        items.sort(key=lambda t: t[0])
        for _, kind, obj in items:
            if kind == 0:
                self.draw_building(surf, obj)
            else:
                self.draw_car(surf, obj)

        # 6) smoke / crash puffs
        for pf in self.puffs:
            sx, sy = cam.project(pf[0], pf[1], pf[2])
            r = int(6 + pf[4] * 16)
            g = int(120 - pf[4] * 40)
            pygame.draw.circle(surf, (g, g, g + 6), (sx, sy), r)

        # 7) arrow above the player (so you can find yourself behind buildings)
        if self.alive:
            sx, sy = cam.project(self.player.x, self.player.y, 55)
            pygame.draw.polygon(surf, (255, 220, 60),
                                [(sx - 8, sy - 14), (sx + 8, sy - 14), (sx, sy)])

        if self.flash > 0:
            surf.blit(self.flash_surf, (0, 0))
        self.draw_hud(surf)

    def draw_building(self, surf, b):
        cam = self.cam
        cx, cy = (b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2
        if b.kind == "tree":
            draw_box(surf, cam, cx, cy, 0, 8, 8, 0, 24, (110, 78, 50))
            draw_box(surf, cam, cx, cy, 0, 34, 34, 24, 34, b.color)
            return
        draw_box(surf, cam, cx, cy, 0, b.x1 - b.x0, b.y1 - b.y0, 0, b.h,
                 b.color, windows=True)
        ax = b.x0 + b.ac[0] * (b.x1 - b.x0)
        ay = b.y0 + b.ac[1] * (b.y1 - b.y0)
        draw_box(surf, cam, ax, ay, 0, 36, 36, b.h, 10, (72, 74, 82))

    def draw_car(self, surf, car):
        cam = self.cam
        sx, sy = cam.project(car.x, car.y)
        surf.blit(self.shadow, (sx - 35, sy - 19))
        fx, fy = math.cos(car.ang), math.sin(car.ang)
        if car.kind == "player":
            body, cabin = (240, 196, 50), (50, 60, 88)
        else:
            body, cabin = (238, 240, 246), (36, 46, 84)
        draw_box(surf, cam, car.x, car.y, car.ang, 64, 34, 4, 14, body)
        # headlights (so you can see which way the car faces)
        draw_box(surf, cam, car.x + fx * 31, car.y + fy * 31, car.ang,
                 4, 26, 8, 5, (255, 244, 160))
        ccx, ccy = car.x - fx * 4, car.y - fy * 4
        draw_box(surf, cam, ccx, ccy, car.ang, 30, 30, 18, 11, cabin)
        if car.kind == "cop":
            lc = (230, 40, 40) if int(self.time * 6) % 2 == 0 else (50, 90, 240)
            draw_box(surf, cam, ccx, ccy, car.ang, 8, 22, 29, 5, lc)

    # ---------------- HUD ----------------
    def panel(self, surf, rect):
        pygame.draw.rect(surf, (24, 26, 38), rect, border_radius=8)
        pygame.draw.rect(surf, (235, 235, 240), rect, 3, border_radius=8)

    def draw_hud(self, surf):
        # wanted stars
        for k in range(5):
            pts = star_points(WIDTH // 2 - 100 + k * 50, 36, 20)
            filled = k < self.stars
            pygame.draw.polygon(surf, (250, 200, 40) if filled else (70, 70, 82), pts)
            pygame.draw.polygon(surf, (160, 110, 20) if filled else (40, 40, 50), pts, 2)

        # cash + score panels
        r = pygame.Rect(WIDTH - 232, 12, 220, 44)
        self.panel(surf, r)
        pygame.draw.rect(surf, (60, 150, 80), (r.x + 12, r.y + 12, 44, 20))
        surf.blit(self.small.render("$", True, WHITE), (r.x + 29, r.y + 12))
        t = self.font.render(str(self.cash), True, (150, 230, 120))
        surf.blit(t, (r.right - 14 - t.get_width(), r.y + 9))

        r = pygame.Rect(WIDTH - 232, 64, 220, 44)
        self.panel(surf, r)
        surf.blit(self.small.render("SCORE", True, (250, 210, 60)), (r.x + 14, r.y + 12))
        t = self.font.render(str(self.score), True, (250, 210, 60))
        surf.blit(t, (r.right - 14 - t.get_width(), r.y + 9))

        # health bar
        hp = max(0.0, self.player.hp) / 100.0
        pygame.draw.rect(surf, (24, 26, 38), (16, 16, 224, 26), border_radius=6)
        col = (80, 210, 90) if hp > 0.5 else (240, 190, 50) if hp > 0.25 else (230, 60, 60)
        pygame.draw.rect(surf, col, (20, 20, int(216 * hp), 18), border_radius=4)
        pygame.draw.rect(surf, (235, 235, 240), (16, 16, 224, 26), 3, border_radius=6)

        if self.alive and self.time < 8:
            msg = self.small.render("A / D  steer      SPACE  drift", True, WHITE)
            surf.blit(msg, (WIDTH // 2 - msg.get_width() // 2, HEIGHT - 40))

        if not self.alive:
            surf.blit(self.dim_surf, (0, 0))
            lines = [
                (self.big, "BUSTED!", (255, 90, 90)),
                (self.font, f"Score: {self.score}     Cops wrecked: {self.kills}", WHITE),
                (self.font, f"Best: {self.best}", WHITE),
                (self.font, "Press SPACE to try again", (250, 210, 60)),
            ]
            y = HEIGHT // 2 - 120
            for font, text, color in lines:
                t = font.render(text, True, color)
                surf.blit(t, (WIDTH // 2 - t.get_width() // 2, y))
                y += t.get_height() + 14


WHITE = (255, 255, 255)



async def main():
    pygame.init()

    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Heist Highway")

    clock = pygame.time.Clock()
    game = Game()

    running = True

    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False

                if (event.key == pygame.K_SPACE and not game.alive
                        and game.dead_t > 0.8):
                    game.reset()

        if not running:
            break

        game.update(dt, pygame.key.get_pressed())
        game.draw(screen)

        pygame.display.flip()

        # Allow the browser to process its events
        await asyncio.sleep(0)

    pygame.quit()


if __name__ == "__main__":
    asyncio.run(main())

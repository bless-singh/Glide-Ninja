import json
import math
import sys
from pathlib import Path
import pygame
import random

FRUIT_NAMES = ["apple", "orange", "lemon", "watermelon"]
_SPRITE_CACHE: dict[str, pygame.Surface] = {}


def _get_sprite(name: str) -> pygame.Surface:
    """Loads and caches a fruit/bomb sprite from assets/."""
    if name not in _SPRITE_CACHE:
        path = getpath() / "assets" / f"{name}.png"
        _SPRITE_CACHE[name] = pygame.image.load(str(path)).convert_alpha()
    return _SPRITE_CACHE[name]

def getpath():
    if getattr(sys, "frozen", False):
        if sys.platform == "darwin":
            return Path(sys.executable).resolve().parents[3]
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent

def import_json():
    with open(getpath()/'config'/'config.json', "r", encoding="utf-8") as file:
        return json.load(file)

def draw_trail(screen, trail: list, color=(0, 235, 255)) -> None:
    """Draws a smooth trail with circles and a color gradient fading to white."""
    n = len(trail)
    for i in range(1, n):
        t = i / n  # 0.0 at the tail (oldest), ~1.0 at the tip (newest)

        # Blend from white (255, 255, 255) at the tail to `color` at the tip
        r = int(255 + (color[0] - 255) * t)
        g = int(255 + (color[1] - 255) * t)
        b = int(255 + (color[2] - 255) * t)
        seg_color = (r, g, b)

        width = i
        pygame.draw.line(screen, seg_color, trail[i - 1], trail[i], width)
        pygame.draw.circle(screen, seg_color, trail[i], max(1, width // 2))

def update_trail(trail: list, tip, max_length: int = 15, smoothing: float = 0.45) -> None:
    """Adds a smoothed fingertip position and removes old ones."""
    if tip is not None:
        if trail:
            prev_x, prev_y = trail[-1]
            sx = int(prev_x + (tip[0] - prev_x) * smoothing)
            sy = int(prev_y + (tip[1] - prev_y) * smoothing)
            trail.append((sx, sy))
        else:
            trail.append(tip)
        if len(trail) > max_length:
            trail.pop(0)
    elif trail:
        # Shrink the trail when the hand is not detected
        trail.pop(0)


def spawn_fruit(width: int, height: int, score: int = 0) -> dict:
    """Creates a fruit (or bomb) at the bottom. Speeds up as score increases."""
    is_bomb = random.random() < 0.2  # 20% chance to spawn a bomb
    speed_boost = 1.0 + min(score * 0.015, 1.0)  # Up to 2x faster at score 50
    sprite_name = "bomb" if is_bomb else random.choice(FRUIT_NAMES)

    return {
        "x": random.randint(150, width - 150),
        "y": height + 30,
        "vx": random.uniform(-3, 3) * speed_boost,
        "vy": random.uniform(-22, -16) * speed_boost,
        "gravity": 0.4*(speed_boost**2),
        "radius": 35,
        "sprite_name": sprite_name,
        "angle": 0.0,
        "is_bomb": is_bomb,
    }


def update_fruits(fruits: list, tip, height: int, slicing: bool, halves: list | None = None, cut_angle: float = 0.0) -> tuple[int, int, bool]:
    """Moves fruits/bombs, checks slices, and returns (scored, missed, hit_bomb)."""
    scored = 0
    missed = 0
    hit_bomb = False

    for fruit in fruits[:]:
        fruit["x"] += fruit["vx"]
        fruit["y"] += fruit["vy"]
        fruit["vy"] += fruit["gravity"]
        speed = (fruit["vx"] ** 2 + fruit["vy"] ** 2) ** 0.5
        fruit["angle"] = (fruit["angle"] + speed * 0.6) % 360

        if slicing and tip is not None:
            dx = tip[0] - fruit["x"]
            dy = tip[1] - fruit["y"]
            if (dx * dx + dy * dy) ** 0.5 < fruit["radius"]:
                fruits.remove(fruit)
                if fruit["is_bomb"]:
                    hit_bomb = True
                else:
                    scored += 1
                    if halves is not None:
                        halves.extend(spawn_split_halves(fruit, cut_angle))
                continue

        if fruit["y"] > height + 60:
            fruits.remove(fruit)
            if not fruit["is_bomb"]:
                missed += 1

    return scored, missed, hit_bomb


def draw_fruits(screen, fruits: list) -> None:
    """Draws spinning fruit and bomb sprites."""
    for fruit in fruits:
        sprite = _get_sprite(fruit["sprite_name"])
        rotated = pygame.transform.rotate(sprite, fruit["angle"])
        rect = rotated.get_rect(center=(int(fruit["x"]), int(fruit["y"])))
        screen.blit(rotated, rect)


def get_slice_angle(trail: list) -> float:
    """Returns the angle (in radians) of the latest slice movement."""
    if len(trail) < 2:
        return 0.0
    dx = trail[-1][0] - trail[-2][0]
    dy = trail[-1][1] - trail[-2][1]
    return math.atan2(dy, dx)


def spawn_split_halves(fruit: dict, cut_angle: float = 0.0) -> list[dict]:
    """Creates two half-fruit pieces that fly apart perpendicular to the cut angle."""
    nx = -math.sin(cut_angle)
    ny = math.cos(cut_angle)
    angle_deg = math.degrees(-cut_angle)
    return [
        {
            "x": fruit["x"] - nx * 6,
            "y": fruit["y"] - ny * 6,
            "vx": fruit["vx"] - nx * 3.5,
            "vy": min(fruit["vy"], -4.0) - ny * 2.0,
            "gravity": fruit["gravity"],
            "radius": fruit["radius"],
            "sprite_name": fruit["sprite_name"],
            "side": "top",
            "angle": angle_deg,
        },
        {
            "x": fruit["x"] + nx * 6,
            "y": fruit["y"] + ny * 6,
            "vx": fruit["vx"] + nx * 3.5,
            "vy": min(fruit["vy"], -4.0) + ny * 2.0,
            "gravity": fruit["gravity"],
            "radius": fruit["radius"],
            "sprite_name": fruit["sprite_name"],
            "side": "bottom",
            "angle": angle_deg,
        },
    ]


def update_split_halves(halves: list, height: int) -> None:
    """Moves sliced fruit halves and removes them once off-screen."""
    for half in halves[:]:
        half["x"] += half["vx"]
        half["y"] += half["vy"]
        half["vy"] += half["gravity"]
        if half["y"] > height + 60:
            halves.remove(half)


def draw_split_halves(screen, halves: list) -> None:
    """Draws each sliced fruit half rotated to match the cut angle (no spinning)."""
    for half in halves:
        r = half["radius"]
        sprite = _get_sprite(half["sprite_name"])
        surf = sprite.copy()
        # Clear the opposite half (horizontal cut before rotation)
        if half["side"] == "top":
            surf.fill((0, 0, 0, 0), rect=pygame.Rect(0, r, r * 2, r))
        else:
            surf.fill((0, 0, 0, 0), rect=pygame.Rect(0, 0, r * 2, r))
        rotated = pygame.transform.rotate(surf, half.get("angle", 0.0))
        rect = rotated.get_rect(center=(int(half["x"]), int(half["y"])))
        screen.blit(rotated, rect)

def is_slicing(trail: list, min_speed: float = 12.0) -> bool:
    """Returns True only if the fingertip moved at least `min_speed` pixels since the last frame."""
    if len(trail) < 2:
        return False
    dx = trail[-1][0] - trail[-2][0]
    dy = trail[-1][1] - trail[-2][1]
    return (dx * dx + dy * dy) ** 0.5 >= min_speed

def draw_hearts(screen, lives: int, width: int, max_lives: int = 3) -> None:
    """Draws heart icons in the top-right corner."""
    for i in range(max_lives):
        color = (255, 50, 70) if i < lives else (80, 80, 80)
        cx = width - 40 - i * 45  # Right-to-left spacing
        cy = 35
        pygame.draw.circle(screen, color, (cx - 7, cy - 4), 8)
        pygame.draw.circle(screen, color, (cx + 7, cy - 4), 8)
        pygame.draw.polygon(screen, color, [(cx - 15, cy - 2), (cx + 15, cy - 2), (cx, cy + 14)])
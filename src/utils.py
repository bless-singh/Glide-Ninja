import json
import sys
from pathlib import Path
import pygame
import random

FRUIT_COLORS = [
    (255, 60, 60),    # Red (apple)
    (255, 165, 0),    # Orange
    (255, 230, 50),   # Yellow (lemon)
    (80, 220, 100),   # Green (watermelon)
]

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

def update_trail(trail: list, tip, max_length: int = 15) -> None:
    """Adds the new fingertip position and removes old ones."""
    if tip is not None:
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

    return {
        "x": random.randint(150, width - 150),
        "y": height + 30,
        "vx": random.uniform(-3, 3) * speed_boost,
        "vy": random.uniform(-22, -16) * speed_boost,
        "gravity": 0.4*(speed_boost**2),
        "radius": 35,
        "color": (30, 30, 30) if is_bomb else random.choice(FRUIT_COLORS),
        "is_bomb": is_bomb,
    }


def update_fruits(fruits: list, tip, height: int, slicing: bool) -> tuple[int, int, bool]:
    """Moves fruits/bombs, checks slices, and returns (scored, missed, hit_bomb)."""
    scored = 0
    missed = 0
    hit_bomb = False

    for fruit in fruits[:]:
        fruit["x"] += fruit["vx"]
        fruit["y"] += fruit["vy"]
        fruit["vy"] += fruit["gravity"]

        if slicing and tip is not None:
            dx = tip[0] - fruit["x"]
            dy = tip[1] - fruit["y"]
            if (dx * dx + dy * dy) ** 0.5 < fruit["radius"]:
                fruits.remove(fruit)
                if fruit["is_bomb"]:
                    hit_bomb = True
                else:
                    scored += 1
                continue

        if fruit["y"] > height + 60:
            fruits.remove(fruit)
            if not fruit["is_bomb"]:
                missed += 1

    return scored, missed, hit_bomb


def draw_fruits(screen, fruits: list) -> None:
    """Draws fruits as colored circles and bombs as dark circles with a red outline."""
    for fruit in fruits:
        pos = (int(fruit["x"]), int(fruit["y"]))
        pygame.draw.circle(screen, fruit["color"], pos, fruit["radius"])
        if fruit["is_bomb"]:
            pygame.draw.circle(screen, (255, 50, 50), pos, fruit["radius"], 4)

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
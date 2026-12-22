import cv2
import mediapipe as mp
import pygame
import random

from utils import *
from tracker import *
from db import init_db, submit_score_async, fetch_scores_async


WIDTH, HEIGHT = from_json['window']['width'], from_json['window']['height']
MODEL_PATH = getpath() / "config" / "hand_landmarker.task"


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Glide-Ninja")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont(None,48)
    small_font = pygame.font.SysFont(None, 36)
    big_font = pygame.font.SysFont(None,96)

    init_db()
    
    tracking_cfg = from_json.get("tracking", {})
    cap, landmarker, last_ts = create_tracker(
        MODEL_PATH,
        camera_index=from_json.get("camera", {}).get("index", 0),
        min_detection_confidence=tracking_cfg.get("min_detection_confidence", 0.5),
        min_presence_confidence=tracking_cfg.get("min_presence_confidence", 0.5),
        min_tracking_confidence=tracking_cfg.get("min_tracking_confidence", 0.5),
    )
    trail = []
    fruits=[]
    halves = []
    score=0
    lives=3
    frame_count=0
    game_started = False
    game_over = False
    player_name = ""
    score_submitted = False
    loading_scores = False
    top_scores = []
    running = True

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif not game_started and event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    game_started = True
            elif game_over and event.type == pygame.KEYDOWN:
                if not score_submitted:
                    if event.key == pygame.K_RETURN:
                        score_submitted = True
                        loading_scores = True
                        def _on_scores(scores):
                            nonlocal top_scores, loading_scores
                            top_scores = scores
                            loading_scores = False
                        submit_score_async(player_name, score, _on_scores, 5)
                    elif event.key == pygame.K_ESCAPE:
                        score_submitted = True
                        loading_scores = True
                        def _on_scores(scores):
                            nonlocal top_scores, loading_scores
                            top_scores = scores
                            loading_scores = False
                        fetch_scores_async(_on_scores, 5)
                    elif event.key == pygame.K_BACKSPACE:
                        player_name = player_name[:-1]
                    elif len(player_name) < 20 and event.unicode.isprintable() and event.unicode != "":
                        player_name += event.unicode
                else:
                    if event.key == pygame.K_r:
                        score = 0
                        lives = 3
                        fruits.clear()
                        halves.clear()
                        trail.clear()
                        game_over = False
                        score_submitted = False
                        top_scores = []
                    elif event.key == pygame.K_q:
                        running = False

        # 1. Get index fingertip from webcam
        tip, frame, last_ts = get_index_tip(cap, landmarker, last_ts, WIDTH, HEIGHT)

        # 2. Show webcam frame as background
        if frame is not None:
            rgb = cv2.cvtColor(cv2.resize(frame, (WIDTH, HEIGHT)), cv2.COLOR_BGR2RGB)
            bg = pygame.image.frombuffer(rgb.tobytes(), (WIDTH, HEIGHT), "RGB")
            screen.blit(bg, (0, 0))

         # 3. Update trail and check if the finger is moving fast enough to slice
        if not game_started:
            update_trail(trail, tip)
            draw_trail(screen, trail)
            if is_slicing(trail):
                game_started = True

            title = big_font.render("GLIDE-NINJA", True, (0, 235, 255))
            start_hint = font.render("Slice or Press SPACE to Start", True, (255, 255, 255))
            screen.blit(title, title.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 40)))
            screen.blit(start_hint, start_hint.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 30)))
        elif not game_over:
            update_trail(trail, tip)
            slicing = is_slicing(trail)

        # 4. Spawn a wave of fruits/bombs every 50 frames
            frame_count += 1
            if frame_count % 50 == 0:
                wave_size = random.randint(1, min(4, 1 + score // 15))
                for _ in range(wave_size):
                    fruits.append(spawn_fruit(WIDTH, HEIGHT, score))

        # 5. Update & draw fruits, split halves, trail, and score
            points, missed, hit_bomb = update_fruits(fruits, tip, HEIGHT, slicing, halves, get_slice_angle(trail))
            update_split_halves(halves, HEIGHT)
            score += points
            lives -= missed
            if hit_bomb or lives <= 0:
                lives = 0
                game_over = True

            draw_fruits(screen, fruits)
            draw_split_halves(screen, halves)
            draw_trail(screen, trail)
        else:
            screen.fill((0, 0, 0))
            # Game Over splash screen
            title = big_font.render("GAME OVER", True, (255, 60, 60))
            final = font.render(f"Final Score: {score}", True, (255, 255, 255))
            screen.blit(title, title.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 180)))
            screen.blit(final, final.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 115)))

            if not score_submitted:
                prompt = font.render(f"Enter Name: {player_name}_", True, (0, 235, 255))
                sub_hint = small_font.render("Press ENTER to Save Score  |  ESC to Skip", True, (200, 200, 200))
                screen.blit(prompt, prompt.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 20)))
                screen.blit(sub_hint, sub_hint.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 35)))
            else:
                lb_title = font.render("TOP HIGH SCORES", True, (255, 215, 0))
                screen.blit(lb_title, lb_title.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 45)))
                if loading_scores:
                    loading_txt = small_font.render("Saving & loading leaderboard...", True, (200, 200, 200))
                    screen.blit(loading_txt, loading_txt.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 30)))
                elif top_scores:
                    for idx, (name, s) in enumerate(top_scores, start=1):
                        row = small_font.render(f"{idx}. {name} - {s}", True, (255, 255, 255))
                        screen.blit(row, row.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 5 + idx * 32)))
                else:
                    no_scores = small_font.render("No scores available (DB offline)", True, (160, 160, 160))
                    screen.blit(no_scores, no_scores.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 30)))

                hint = font.render("Press R to Restart or Q to Quit", True, (200, 200, 200))
                screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 210)))

        # HUD: Score (top-left) and Hearts (top-right)
        score_text = font.render(f"Score: {score}", True, (0, 0, 0))
        screen.blit(score_text, (20, 20))
        draw_hearts(screen, lives, WIDTH)

        pygame.display.flip()
        clock.tick(60)

    close_tracker(cap, landmarker)
    pygame.quit()


if __name__ == "__main__":
    main()
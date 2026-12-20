import cv2
import mediapipe as mp
import pygame

from utils import *
from tracker import *


WIDTH, HEIGHT = from_json['window']['width'], from_json['window']['height']
MODEL_PATH = getpath() / "config" / "hand_landmarker.task"


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Glide-Ninja")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont(None,48)
    big_font = pygame.font.SysFont(None,96)
    
    cap, landmarker, last_ts = create_tracker(MODEL_PATH)
    trail = []
    fruits=[]
    score=0
    lives=3
    frame_count=0
    game_over = False
    running = True

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif game_over and event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    score = 0
                    lives = 3
                    fruits.clear()
                    trail.clear()
                    game_over = False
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
        if not game_over:
            update_trail(trail, tip)
            slicing = is_slicing(trail)

        # 4. Spawn a new fruit/bomb every 60 frames (~1 second)
            frame_count += 1
            if frame_count % 50 == 0:
                fruits.append(spawn_fruit(WIDTH, HEIGHT, score))

        # 5. Update & draw fruits, trail, and score
            points, missed, hit_bomb = update_fruits(fruits, tip, HEIGHT, slicing)
            score += points
            lives -= missed
            if hit_bomb or lives <= 0:
                lives = 0
                game_over = True

            draw_fruits(screen, fruits)
            draw_trail(screen, trail)
        else:
            screen.fill((0,0,0))
                # Game Over splash screen
            title = big_font.render("GAME OVER", True, (255, 60, 60))
            final = font.render(f"Final Score: {score}", True, (255, 255, 255))
            hint = font.render("Press R to Restart or Q to Quit", True, (200, 200, 200))

            screen.blit(title, title.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 60)))
            screen.blit(final, final.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 10)))
            screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 65)))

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
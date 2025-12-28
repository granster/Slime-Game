import pygame
import pymunk
import pymunk.pygame_util
import random
import math
import threading
import pytchat
import time

# --- CONFIGURATION ---
VIDEO_ID = "0J_ykIRpY-A" 
WIDTH, HEIGHT = 1000, 500
FPS = 60

# --- SETUP ---
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption(f"Sumo Slimes: {VIDEO_ID}")
clock = pygame.time.Clock()

name_font = pygame.font.SysFont("Arial", 12, bold=True)
score_font = pygame.font.SysFont("Arial Black", 24)
status_font = pygame.font.SysFont("Arial", 14, bold=True)
win_font = pygame.font.SysFont("Arial Black", 60)

# --- PHYSICS ---
space = pymunk.Space()
space.gravity = (0, 900) 
space.damping = 0.8

floor_y = HEIGHT - 30
floor = pymunk.Segment(space.static_body, (-500, floor_y), (WIDTH+500, floor_y), 5)
floor.friction = 0.6
floor.elasticity = 0.1
space.add(floor)

# --- SLIME CLASS ---
class Slime:
    def __init__(self, team_id, x, y, name="Player"):
        self.team_id = team_id 
        self.name = name
        self.radius = random.randint(15, 20)
        mass = self.radius * 0.15 
        
        moment = pymunk.moment_for_circle(mass, 0, self.radius)
        self.body = pymunk.Body(mass, moment)
        self.body.position = (x, y)
        
        self.shape = pymunk.Circle(self.body, self.radius)
        self.shape.elasticity = 0.6 
        self.shape.friction = 0.5
        self.shape.collision_type = team_id 
        
        space.add(self.body, self.shape)
        
        self.color = (230, 50, 50) if team_id == 1 else (50, 100, 255)
        self.eye_offset = random.uniform(-0.5, 0.5)
        self.name_surf = name_font.render(name[:10], True, (255, 255, 255)) 

    def update_ai(self):
        if self.body.position.y > floor_y - self.radius - 10:
            force = self.body.mass * 350
            hop = self.body.mass * random.randint(50, 600)
            if self.team_id == 1: 
                self.body.apply_force_at_local_point((force, -hop), (0,0))
            else: 
                self.body.apply_force_at_local_point((-force, -hop), (0,0))

    def draw(self, surface):
        pos = self.body.position
        angle = self.body.angle + self.eye_offset
        pygame.draw.circle(surface, self.color, (int(pos.x), int(pos.y)), self.radius)
        pygame.draw.circle(surface, (30,30,30), (int(pos.x), int(pos.y)), self.radius, 2)
        
        eye_dist = self.radius * 0.5
        ex = pos.x + math.cos(angle) * eye_dist
        ey = pos.y + math.sin(angle) * eye_dist
        pygame.draw.circle(surface, (255,255,255), (int(ex), int(ey-4)), 5)
        pygame.draw.circle(surface, (255,255,255), (int(ex), int(ey+4)), 5)
        pygame.draw.circle(surface, (0,0,0), (int(ex+1), int(ey-4)), 2)
        pygame.draw.circle(surface, (0,0,0), (int(ex+1), int(ey+4)), 2)

        text_rect = self.name_surf.get_rect(center=(int(pos.x), int(pos.y - self.radius - 10)))
        bg_rect = text_rect.inflate(4, 4)
        pygame.draw.rect(surface, (0,0,0), bg_rect, border_radius=4)
        surface.blit(self.name_surf, text_rect)

slimes = []
spawn_queue = [] 

def spawn_slime(team, name="Player"):
    x = random.randint(50, 300) if team == 1 else random.randint(WIDTH-300, WIDTH-50)
    y = -50 
    slimes.append(Slime(team, x, y, name))

# --- GLOBAL CONNECTION VARIABLES ---
chat_obj = None
connection_status = "STARTING..."
connection_color = (255, 255, 0)
last_reconnect_attempt = 0

# --- BACKGROUND LISTENER (READ ONLY) ---
# This thread ONLY reads. It never Creates.
def chat_listener():
    global chat_obj
    while True:
        if chat_obj and chat_obj.is_alive():
            try:
                for c in chat_obj.get().sync_items():
                    msg = c.message
                    name = c.author.name
                    print(f"CHAT [{name}]: {msg}")
                    if "1" in msg: spawn_queue.append((1, name))
                    elif "2" in msg: spawn_queue.append((2, name))
            except:
                pass 
        time.sleep(0.5) # Rest a bit so we don't fry the CPU

threading.Thread(target=chat_listener, daemon=True).start()

# --- MAIN LOOP ---
running = True
winner = None
reset_timer = 0

# Start with bots
for i in range(5): spawn_queue.append((1, f"RedBot{i}"))
for i in range(5): spawn_queue.append((2, f"BlueBot{i}"))

while running:
    current_time = time.time()
    
    # --- CONNECTION MANAGER (RUNS IN MAIN THREAD) ---
    # We check connection here because only the Main Thread is allowed to fix it.
    if chat_obj is None or not chat_obj.is_alive():
        connection_status = "DISCONNECTED"
        connection_color = (255, 0, 0)
        
        # Try to reconnect every 5 seconds
        if current_time - last_reconnect_attempt > 5:
            last_reconnect_attempt = current_time
            connection_status = "CONNECTING..."
            connection_color = (255, 255, 0)
            print("--- MAIN THREAD: ATTEMPTING CONNECT ---")
            try:
                # Creation happens HERE (Main Thread) -> No Error
                chat_obj = pytchat.create(video_id=VIDEO_ID)
                if chat_obj.is_alive():
                    connection_status = "CONNECTED"
                    connection_color = (0, 255, 0)
                    print("--- CONNECTED ---")
            except Exception as e:
                print(f"--- CONNECT FAILED: {e} ---")
    else:
        # If alive, ensure status is green
        connection_status = "CONNECTED"
        connection_color = (0, 255, 0)

    # --- GAME EVENTS ---
    for event in pygame.event.get():
        if event.type == pygame.QUIT: running = False
        if event.type == pygame.MOUSEBUTTONDOWN:
            spawn_queue.append((1 if event.button == 1 else 2, "Clicker"))

    # Process Queue
    while len(spawn_queue) > 0:
        team_req, name_req = spawn_queue.pop(0)
        spawn_slime(team_req, name_req)

    # Physics
    for _ in range(3): space.step(1/180.0)

    # Logic
    active_slimes = []
    for s in slimes:
        s.update_ai()
        if s.body.position.y < HEIGHT + 200 and -100 < s.body.position.x < WIDTH + 100:
            active_slimes.append(s)
        else:
            space.remove(s.body, s.shape)
    slimes = active_slimes

    # Win Check
    r_count = len([s for s in slimes if s.team_id == 1])
    b_count = len([s for s in slimes if s.team_id == 2])
    
    if winner is None:
        if r_count == 0 and b_count > 0:
            winner = "BLUE WINS!"
            reset_timer = time.time()
        elif b_count == 0 and r_count > 0:
            winner = "RED WINS!"
            reset_timer = time.time()
    else:
        if time.time() - reset_timer > 4:
            winner = None
            for s in slimes: space.remove(s.body, s.shape)
            slimes.clear()
            for i in range(5): spawn_queue.append((1, f"RedBot{i}"))
            for i in range(5): spawn_queue.append((2, f"BlueBot{i}"))

    # Draw
    screen.fill((30, 32, 40))
    pygame.draw.rect(screen, (40, 40, 50), (0, floor_y, WIDTH, HEIGHT-floor_y))
    pygame.draw.line(screen, (255, 50, 50), (0, floor_y), (300, floor_y), 4)
    pygame.draw.line(screen, (50, 100, 255), (WIDTH-300, floor_y), (WIDTH, floor_y), 4)

    for s in slimes: s.draw(screen)

    if winner:
        text = win_font.render(winner, True, (255, 255, 255))
        rect = text.get_rect(center=(WIDTH/2, HEIGHT/2))
        screen.blit(text, rect)
    else:
        total = r_count + b_count if r_count + b_count > 0 else 1
        split = (r_count / total) * WIDTH
        pygame.draw.rect(screen, (200, 50, 50), (0, 0, split, 25))
        pygame.draw.rect(screen, (50, 100, 255), (split, 0, WIDTH-split, 25))
        score_text = score_font.render(f"{r_count}  vs  {b_count}", True, (255, 255, 255))
        screen.blit(score_text, score_text.get_rect(center=(WIDTH/2, 50)))

    # Status UI
    status_surf = status_font.render(f"STATUS: {connection_status}", True, connection_color)
    status_bg = status_surf.get_rect(topright=(WIDTH - 10, 35))
    pygame.draw.rect(screen, (0, 0, 0), status_bg.inflate(10, 5))
    screen.blit(status_surf, status_bg)

    pygame.display.flip()
    clock.tick(FPS)

pygame.quit()
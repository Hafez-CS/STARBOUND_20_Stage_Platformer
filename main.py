import pygame
import random
import math
import sys

# STARBOUND: 20-stage classic side-scrolling platform adventure
# Original characters and procedural graphics; no external assets required.

pygame.init()
pygame.display.set_caption("STARBOUND — 20 Worlds of Adventure")
W, H = 1000, 640
screen = pygame.display.set_mode((W, H))
clock = pygame.time.Clock()
FONT = pygame.font.SysFont("verdana", 20, bold=True)
SMALL = pygame.font.SysFont("verdana", 14, bold=True)
BIG = pygame.font.SysFont("verdana", 38, bold=True)

TILE = 40
ROWS = H // TILE
GRAVITY = 0.62
MAX_FALL = 13

SKY = [(111, 202, 255), (153, 222, 255), (255, 190, 125), (119, 190, 236),
       (188, 174, 255), (102, 210, 194), (255, 163, 185), (70, 125, 190)]
WORLD_NAMES = [
    "Green Meadows", "Mushroom Valley", "Sunset Dunes", "Crystal Caverns",
    "Cloudtop Heights", "Frostfall Ridge", "Clockwork Crossing", "Coral Coast",
    "Moonlit Forest", "Volcano Run", "Skyrail Summit", "Emerald Ruins",
    "Candy Canyon", "Stormfront Isle", "Starfall Pass", "Ancient Aqueduct",
    "Neon Nightscape", "Obsidian Depths", "Celestial Garden", "The Final Frontier"
]
COLORS = [(83,180,79),(222,91,71),(224,180,74),(112,105,161),(104,191,220),
          (180,224,245),(172,115,65),(60,169,173),(55,124,91),(203,76,49),
          (107,145,220),(68,150,100),(231,119,174),(76,105,151),(76,80,163),
          (71,158,170),(80,224,205),(93,80,100),(104,211,139),(250,205,80)]

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

class Level:
    def __init__(self, index):
        self.index = index
        self.name = WORLD_NAMES[index]
        self.sky = SKY[index % len(SKY)]
        self.accent = COLORS[index]
        self.width = 150 + index * 5
        self.tiles = {}
        self.coins = []
        self.enemies = []
        self.powerups = []
        self.flag_x = (self.width - 7) * TILE
        self.make()

    def make(self):
        rng = random.Random(9000 + self.index)
        # Main ground with carefully spaced gaps. Gaps grow slightly with difficulty.
        x = 0
        while x < self.width:
            seg = rng.randint(13, 22)
            if x == 0:
                seg = 20
            for tx in range(x, min(x + seg, self.width)):
                self.tiles[(tx, ROWS-1)] = 1
                self.tiles[(tx, ROWS-2)] = 1
            x += seg
            if x < self.width - 12:
                gap = rng.randint(1, min(2 + self.index // 5, 4))
                x += gap
        # Raised platforms, blocks, coins and occasional pipes/columns.
        for n in range(14 + self.index * 2):
            px = rng.randint(8, self.width - 16)
            py = rng.randint(7, ROWS - 5)
            length = rng.randint(2, 5 if self.index < 10 else 6)
            # Keep a safe corridor near start and finish.
            if px < 13 or px > self.width - 14:
                continue
            for tx in range(px, min(px + length, self.width - 2)):
                self.tiles[(tx, py)] = 2 if rng.random() < .27 else 1
            if rng.random() < .72:
                for tx in range(px, min(px + length, self.width - 2)):
                    if rng.random() < .8:
                        self.coins.append(pygame.Rect(tx*TILE+12, py*TILE-28, 16, 16))
        # Small coin arcs above ground.
        for n in range(18 + self.index):
            cx = rng.randint(5, self.width - 8)
            cy = rng.randint(ROWS-7, ROWS-4)
            if (cx, ROWS-1) not in self.tiles:
                continue
            self.coins.append(pygame.Rect(cx*TILE+12, cy*TILE, 16, 16))
        # Enemies sit on the ground or platforms, never at the spawn.
        for n in range(5 + self.index):
            ex = rng.randint(14, self.width - 12)
            if ex < 18:
                continue
            ey = ROWS-3
            # Find a nearby surface.
            for yy in range(ROWS-3, 3, -1):
                if (ex, yy+1) in self.tiles:
                    ey = yy
                    break
            self.enemies.append({"rect": pygame.Rect(ex*TILE+4, ey*TILE-26, 32, 26),
                                "x": ex*TILE+4, "dir": rng.choice([-1,1]),
                                "speed": 1.0 + min(self.index*.07, 1.4), "alive": True})
        # A few elevated platforms close to the finish create a final jump challenge.
        for tx, ty, ln in [(self.width-17, ROWS-5, 3), (self.width-12, ROWS-7, 3), (self.width-8, ROWS-5, 2)]:
            for xx in range(tx, tx+ln):
                self.tiles[(xx, ty)] = 1
        self.coins.append(pygame.Rect((self.width-10)*TILE+10, (ROWS-8)*TILE, 20, 20))

    def solid_rects(self, rect):
        out = []
        x1 = max(0, rect.left // TILE - 1)
        x2 = min(self.width, rect.right // TILE + 2)
        y1 = max(0, rect.top // TILE - 1)
        y2 = min(ROWS, rect.bottom // TILE + 2)
        for tx in range(x1, x2):
            for ty in range(y1, y2):
                if (tx, ty) in self.tiles:
                    out.append(pygame.Rect(tx*TILE, ty*TILE, TILE, TILE))
        return out

class Player:
    def __init__(self):
        self.rect = pygame.Rect(90, 400, 28, 36)
        self.vx = 0
        self.vy = 0
        self.on_ground = False
        self.facing = 1
        self.lives = 3
        self.coins = 0
        self.score = 0
        self.invuln = 0
        self.jump_buffer = 0

    def respawn(self):
        self.rect.topleft = (90, 400)
        self.vx = self.vy = 0
        self.invuln = 90

def draw_text(surf, text, font, color, x, y, shadow=True):
    if shadow:
        sh = font.render(text, True, (30, 38, 54))
        surf.blit(sh, (x+2, y+2))
    img = font.render(text, True, color)
    surf.blit(img, (x, y))

def draw_background(surface, cam, level):
    surface.fill(level.sky)
    # Sun/moon glow
    orb_x = int(790 - cam*.12) % (W+180) - 60
    pygame.draw.circle(surface, (255, 244, 180), (orb_x, 105), 38)
    pygame.draw.circle(surface, (255, 255, 228), (orb_x-9, 96), 25)
    # distant hills and clouds, parallax
    for i in range(9):
        hx = int(i*180 - (cam*.18)%180)
        pygame.draw.ellipse(surface, tuple(int(c*.78) for c in level.sky), (hx, 360, 250, 180))
        pygame.draw.ellipse(surface, level.accent, (hx+30, 390, 180, 140))
    for i in range(7):
        cx = int(i*210 - (cam*.35)%210)
        cy = 80 + (i*37)%120
        pygame.draw.ellipse(surface, (255,255,255), (cx,cy,75,28))
        pygame.draw.ellipse(surface, (255,255,255), (cx+20,cy-12,44,38))
        pygame.draw.ellipse(surface, (255,255,255), (cx+42,cy,60,26))

def draw_tile(surface, rect, kind, accent):
    if kind == 1:
        pygame.draw.rect(surface, (117, 74, 43), rect)
        pygame.draw.rect(surface, accent, (rect.x, rect.y, rect.w, 9))
        pygame.draw.line(surface, (255,255,255), (rect.x,rect.y+9),(rect.right,rect.y+9),2)
        for xx in range(rect.x+7, rect.right, 14):
            pygame.draw.circle(surface, (95,61,42), (xx, rect.y+22), 2)
    else:
        pygame.draw.rect(surface, (190, 104, 48), rect)
        pygame.draw.rect(surface, (255, 184, 88), (rect.x+2,rect.y+2,rect.w-4,rect.h-4), 3)
        pygame.draw.line(surface, (115,64,38), (rect.x,rect.centery),(rect.right,rect.centery),2)
        pygame.draw.line(surface, (115,64,38), (rect.centerx,rect.y),(rect.centerx,rect.bottom),2)

def draw_player(surface, player, cam):
    if player.invuln > 0 and (player.invuln//5)%2 == 0:
        return
    x = int(player.rect.x-cam)
    y = player.rect.y
    # Original hero: teal explorer with orange scarf and expressive eyes.
    pygame.draw.ellipse(surface, (30, 46, 68), (x-3,y+31,34,9))
    pygame.draw.rect(surface, (26, 156, 170), (x+3,y+13,22,20), border_radius=6)
    pygame.draw.rect(surface, (247, 128, 68), (x+1,y+16,26,6), border_radius=3)
    pygame.draw.circle(surface, (255, 218, 172), (x+14,y+8), 11)
    pygame.draw.arc(surface, (35, 57, 73), (x+3,y-3,23,17), math.pi, math.tau, 5)
    eye_x = x + (18 if player.facing > 0 else 9)
    pygame.draw.circle(surface, (255,255,255), (eye_x,y+7), 3)
    pygame.draw.circle(surface, (24,39,54), (eye_x+player.facing,y+7), 1)
    pygame.draw.rect(surface, (35,57,73), (x+4,y+29,8,7), border_radius=2)
    pygame.draw.rect(surface, (35,57,73), (x+17,y+29,8,7), border_radius=2)

def draw_enemy(surface, enemy, cam, accent):
    r = enemy["rect"].move(-int(cam),0)
    # round little critter
    pygame.draw.ellipse(surface, (48, 44, 66), (r.x-2,r.y+18,r.w+4,10))
    pygame.draw.ellipse(surface, (222, 77, 94), r)
    pygame.draw.ellipse(surface, (255, 153, 142), (r.x+5,r.y+3,r.w-10,10))
    pygame.draw.circle(surface, (255,255,255), (r.x+10,r.y+10), 4)
    pygame.draw.circle(surface, (255,255,255), (r.x+23,r.y+10), 4)
    pygame.draw.circle(surface, (30,35,49), (r.x+11,r.y+11), 2)
    pygame.draw.circle(surface, (30,35,49), (r.x+22,r.y+11), 2)

def draw_hud(surface, player, level, level_index):
    pygame.draw.rect(surface, (22, 31, 53), (0,0,W,54))
    pygame.draw.line(surface, (91, 225, 216), (0,53),(W,53),2)
    draw_text(surface, f"STAGE {level_index+1:02d}/20", SMALL, (255,255,255), 18, 17)
    draw_text(surface, level.name, SMALL, (255,224,139), 170, 17)
    draw_text(surface, f"SCORE {player.score:07d}", SMALL, (255,255,255), 450, 17)
    draw_text(surface, f"COINS {player.coins:03d}", SMALL, (255,224,75), 650, 17)
    draw_text(surface, f"LIVES {player.lives}", SMALL, (255,153,153), 825, 17)

def draw_title():
    screen.fill((22, 35, 69))
    for i in range(70):
        x = (i*137+23)%W
        y = (i*71+17)%H
        pygame.draw.circle(screen, (145, 214, 255), (x,y), 1+(i%2))
    pygame.draw.circle(screen, (255,222,122), (500,210), 84)
    pygame.draw.circle(screen, (255,245,190), (472,185), 30)
    draw_text(screen, "STARBOUND", BIG, (255,255,255), 338, 290)
    draw_text(screen, "A 20-STAGE PLATFORM ADVENTURE", FONT, (114,235,225), 292, 345)
    draw_text(screen, "Move: A/D or arrows     Jump: W / Up / Space", SMALL, (255,255,255), 285, 435)
    draw_text(screen, "Stomp critters, collect coins, and reach the beacon!", SMALL, (255,255,255), 260, 465)
    draw_text(screen, "Press ENTER to begin", FONT, (255,224,139), 380, 525)

def draw_level_select(surface, selected):
    surface.fill((20, 28, 53))
    draw_text(surface, "CHOOSE YOUR STAGE", BIG, (255,255,255), 290, 50)
    draw_text(surface, "All 20 stages are unlocked for testing. Use arrows, press ENTER.", SMALL, (166,225,236), 205, 105)
    for i, name in enumerate(WORLD_NAMES):
        col, row = i%4, i//4
        x, y = 95+col*210, 165+row*82
        r = pygame.Rect(x,y,190,60)
        pygame.draw.rect(surface, COLORS[i], r, border_radius=10)
        if i == selected:
            pygame.draw.rect(surface, (255,255,255), r, 4, border_radius=10)
        draw_text(surface, f"{i+1:02d}. {name}", SMALL, (255,255,255), x+10, y+21, False)
    draw_text(surface, "ENTER: play   ESC: title", SMALL, (255,255,255), 400, 570)

def main():
    player = Player()
    mode = "title"
    level_index = 0
    level = Level(level_index)
    cam = 0
    paused = False
    stage_start_score = 0
    running = True
    while running:
        dt = min(clock.tick(60)/16.6667, 1.6)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if mode == "title" and event.key == pygame.K_RETURN:
                    mode = "select"
                elif mode == "select":
                    if event.key in (pygame.K_RIGHT, pygame.K_d):
                        level_index = (level_index+1)%20
                    elif event.key in (pygame.K_LEFT, pygame.K_a):
                        level_index = (level_index-1)%20
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        level_index = (level_index+4)%20
                    elif event.key in (pygame.K_UP, pygame.K_w):
                        level_index = (level_index-4)%20
                    elif event.key == pygame.K_RETURN:
                        level = Level(level_index)
                        player.respawn()
                        player.lives = max(player.lives, 3)
                        cam = 0
                        paused = False
                        stage_start_score = player.score
                        mode = "playing"
                    elif event.key == pygame.K_ESCAPE:
                        mode = "title"
                elif mode in ("won", "gameover"):
                    if event.key == pygame.K_RETURN:
                        if mode == "won" and level_index < 19:
                            level_index += 1
                            level = Level(level_index)
                            player.respawn()
                            cam = 0
                            mode = "playing"
                        else:
                            player = Player()
                            mode = "select"
                    elif event.key == pygame.K_ESCAPE:
                        mode = "select"
                elif mode == "playing":
                    if event.key == pygame.K_ESCAPE:
                        mode = "select"
                    elif event.key == pygame.K_p:
                        paused = not paused
                    elif event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                        player.jump_buffer = 9

        if mode == "title":
            draw_title()
        elif mode == "select":
            draw_level_select(screen, level_index)
        elif mode in ("won", "gameover"):
            screen.fill((19, 30, 55))
            title = "GALAXY COMPLETE!" if mode == "won" and level_index == 19 else ("STAGE CLEAR!" if mode == "won" else "TRY AGAIN!")
            draw_text(screen, title, BIG, (255,225,130) if mode=="won" else (255,145,145), 320, 220)
            if mode == "won":
                draw_text(screen, f"You cleared {level.name}!", FONT, (255,255,255), 350, 290)
                msg = "Press ENTER for the next stage" if level_index < 19 else "Press ENTER to return to stage select"
            else:
                msg = "Press ENTER to retry or ESC for stage select"
            draw_text(screen, msg, SMALL, (180,225,238), 310, 365)
            draw_text(screen, f"Score: {player.score}     Coins: {player.coins}", SMALL, (255,255,255), 370, 405)
        elif mode == "playing":
            keys = pygame.key.get_pressed()
            if not paused:
                move = 0
                if keys[pygame.K_LEFT] or keys[pygame.K_a]: move -= 1
                if keys[pygame.K_RIGHT] or keys[pygame.K_d]: move += 1
                player.vx = move * 4.4
                if move: player.facing = move
                if player.jump_buffer > 0:
                    player.jump_buffer -= 1
                if player.jump_buffer > 0 and player.on_ground:
                    player.vy = -12.5
                    player.on_ground = False
                    player.jump_buffer = 0
                player.vy = min(MAX_FALL, player.vy + GRAVITY*dt)
                # horizontal collision
                player.rect.x += int(player.vx*dt)
                for tile in level.solid_rects(player.rect):
                    if player.rect.colliderect(tile):
                        if player.vx > 0: player.rect.right = tile.left
                        elif player.vx < 0: player.rect.left = tile.right
                # vertical collision
                player.rect.y += int(player.vy*dt)
                player.on_ground = False
                for tile in level.solid_rects(player.rect):
                    if player.rect.colliderect(tile):
                        if player.vy > 0:
                            player.rect.bottom = tile.top
                            player.vy = 0
                            player.on_ground = True
                        elif player.vy < 0:
                            player.rect.top = tile.bottom
                            player.vy = 0
                # Collect coins
                for coin in level.coins[:]:
                    if player.rect.colliderect(coin):
                        level.coins.remove(coin)
                        player.coins += 1
                        player.score += 100
                # Enemies: stomp from above to defeat; side collision costs a life.
                for enemy in level.enemies:
                    if not enemy["alive"]:
                        continue
                    er = enemy["rect"]
                    enemy["x"] += enemy["dir"]*enemy["speed"]*dt
                    er.x = int(enemy["x"])
                    if er.left < 0 or er.right > level.width*TILE:
                        enemy["dir"] *= -1
                    # turn around when the tile ahead is missing
                    probe_x = er.right+3 if enemy["dir"] > 0 else er.left-3
                    probe = pygame.Rect(probe_x, er.bottom+2, 4, 5)
                    if not any(probe.colliderect(t) for t in level.solid_rects(probe)):
                        enemy["dir"] *= -1
                    if player.rect.colliderect(er) and player.invuln <= 0:
                        if player.vy > 1 and player.rect.bottom-er.top < 19:
                            enemy["alive"] = False
                            player.vy = -8
                            player.score += 250
                        else:
                            player.lives -= 1
                            player.respawn()
                            if player.lives <= 0:
                                mode = "gameover"
                            break
                if player.invuln > 0:
                    player.invuln -= 1
                # Falling into a pit or leaving the world costs one life.
                if player.rect.top > H+60:
                    player.lives -= 1
                    if player.lives <= 0:
                        mode = "gameover"
                    else:
                        player.respawn()
                # Reach beacon to clear stage.
                if player.rect.centerx >= level.flag_x:
                    player.score += 1000 + level_index*100
                    mode = "won"
                cam = clamp(player.rect.centerx-W*.42, 0, level.width*TILE-W)
            draw_background(screen, cam, level)
            # visible tile window
            start_tx = max(0, int(cam//TILE)-1)
            end_tx = min(level.width, int((cam+W)//TILE)+2)
            for (tx,ty), kind in level.tiles.items():
                if start_tx <= tx <= end_tx:
                    rect = pygame.Rect(tx*TILE-int(cam), ty*TILE, TILE, TILE)
                    draw_tile(screen, rect, kind, level.accent)
            # beacon
            fx = int(level.flag_x-cam)
            pygame.draw.rect(screen, (242,245,235), (fx, (ROWS-6)*TILE, 5, 160))
            pygame.draw.polygon(screen, (255,220,90), [(fx+5,(ROWS-6)*TILE+6),(fx+55,(ROWS-6)*TILE+22),(fx+5,(ROWS-6)*TILE+38)])
            pygame.draw.circle(screen, (255,255,220), (fx+2,(ROWS-6)*TILE), 8)
            for coin in level.coins:
                if -30 < coin.x-cam < W+30:
                    cx,cy = int(coin.centerx-cam),coin.centery
                    pygame.draw.ellipse(screen,(255,194,43),(cx-8,cy-11,16,22))
                    pygame.draw.ellipse(screen,(255,237,132),(cx-3,cy-7,5,14))
                    pygame.draw.ellipse(screen,(214,131,23),(cx-8,cy-11,16,22),2)
            for enemy in level.enemies:
                if enemy["alive"] and -60 < enemy["rect"].x-cam < W+60:
                    draw_enemy(screen, enemy, cam, level.accent)
            draw_player(screen, player, cam)
            draw_hud(screen, player, level, level_index)
            if paused:
                pygame.draw.rect(screen,(10,18,35),(300,245,400,150),border_radius=16)
                pygame.draw.rect(screen,(109,228,220),(300,245,400,150),3,border_radius=16)
                draw_text(screen,"PAUSED",BIG,(255,255,255),420,275)
                draw_text(screen,"Press P to continue",SMALL,(180,230,240),405,335)
        pygame.display.flip()
    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()

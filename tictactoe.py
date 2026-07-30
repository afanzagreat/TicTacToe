#!/usr/bin/env python3
"""
Super Smooth Tic Tac Toe – Player vs Hard AI
Ultra-polished animations, juicy feedback, modern UI.
Requires: pygame
"""

import pygame
import sys
import math
import random
from enum import Enum

# ----------------------------------------------------------------------
# Initialization
# ----------------------------------------------------------------------
pygame.init()
pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)

# Try numpy for sound
try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

# ----------------------------------------------------------------------
# Constants
# ----------------------------------------------------------------------
WINDOW_WIDTH, WINDOW_HEIGHT = 800, 600
FPS = 60
GRID_THICKNESS = 5
LINE_WIDTH = 14
BUTTON_RADIUS = 15
SHADOW_OFFSET = 5

# ----------------------------------------------------------------------
# Easing Functions
# ----------------------------------------------------------------------
def ease_out_back(t):
    """Overshoot easing for juicy animations"""
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * pow(t - 1, 3) + c1 * pow(t - 1, 2)

def ease_out_elastic(t):
    """Bouncy elastic easing"""
    if t == 0 or t == 1:
        return t
    c4 = (2 * math.pi) / 3
    return pow(2, -10 * t) * math.sin((t * 10 - 0.75) * c4) + 1

def ease_in_out_cubic(t):
    return t * t * (3 - 2 * t)

def ease_out_quart(t):
    return 1 - pow(1 - t, 4)

def lerp(a, b, t):
    return a + (b - a) * t

# ----------------------------------------------------------------------
# Color Theme
# ----------------------------------------------------------------------
class Theme:
    BG = (15, 15, 20)
    BOARD_BG = (25, 25, 35)
    GRID = (60, 60, 80)
    X_COLOR = (80, 180, 255)
    O_COLOR = (255, 80, 160)
    ACCENT = (140, 80, 255)
    ACCENT_GLOW = (180, 120, 255)
    TEXT = (240, 240, 250)
    TEXT_DIM = (160, 160, 180)
    BUTTON = (40, 40, 55)
    BUTTON_HOVER = (65, 65, 85)
    WIN_LINE = (0, 255, 180)
    SHADOW = (0, 0, 0)
    PARTICLE_COLORS = [(255, 220, 80), (255, 120, 60), (80, 200, 255), (180, 80, 255)]

# ----------------------------------------------------------------------
# Sound Generation
# ----------------------------------------------------------------------
class SoundManager:
    SAMPLE_RATE = 44100

    @staticmethod
    def _make_sine(freq, duration, volume=0.4, fade_out=True):
        if not HAS_NUMPY:
            return pygame.mixer.Sound(buffer=bytes(1000))
        
        samples = int(SoundManager.SAMPLE_RATE * duration)
        t = np.linspace(0, duration, samples, endpoint=False)
        wave = np.sin(2 * np.pi * freq * t) * (32767 * volume)
        
        if fade_out:
            fade = np.exp(-t * 3)  # Exponential fade
            wave = wave * fade
            
        wave = wave.astype(np.int16)
        stereo = np.column_stack((wave, wave.copy()))
        return pygame.sndarray.make_sound(stereo)

    @staticmethod
    def create_sounds():
        sounds = {
            "click": SoundManager._make_sine(600, 0.06, 0.3, False),
            "place_x": SoundManager._make_sine(440, 0.12, 0.35, True),
            "place_o": SoundManager._make_sine(330, 0.12, 0.35, True),
            "win": SoundManager._make_sine(523, 0.6, 0.5, True),
            "lose": SoundManager._make_sine(180, 0.7, 0.45, True),
            "draw": SoundManager._make_sine(300, 0.4, 0.4, True),
            "hover": SoundManager._make_sine(800, 0.02, 0.2, False),
        }
        
        # Background music
        if HAS_NUMPY:
            dur = 3.0
            t = np.linspace(0, dur, int(SoundManager.SAMPLE_RATE * dur), endpoint=False)
            music = (np.sin(2*np.pi*110*t) * 0.1 + 
                    np.sin(2*np.pi*165*t) * 0.08 +
                    np.sin(2*np.pi*220*t) * 0.06) * 0.4
            music = music.astype(np.int16)
            sounds["music"] = pygame.sndarray.make_sound(np.column_stack((music, music.copy())))
        else:
            sounds["music"] = None
            
        return sounds

# ----------------------------------------------------------------------
# Particle System
# ----------------------------------------------------------------------
class Particle:
    def __init__(self, x, y, vx, vy, color, size, lifetime):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.color = color
        self.size = size
        self.lifetime = lifetime
        self.max_lifetime = lifetime
        self.rotation = random.uniform(0, 360)
        self.rot_speed = random.uniform(-200, 200)

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 300 * dt  # gravity
        self.lifetime -= dt
        self.rotation += self.rot_speed * dt
        return self.lifetime > 0

    def draw(self, surface):
        alpha = max(0, min(255, int(255 * (self.lifetime / self.max_lifetime))))
        size = max(1, int(self.size * (self.lifetime / self.max_lifetime)))
        color = (*self.color, alpha)
        
        # Create rotating square particle
        surf = pygame.Surface((size*2, size*2), pygame.SRCALPHA)
        pygame.draw.rect(surf, color, (size//2, size//2, size, size))
        rotated = pygame.transform.rotate(surf, self.rotation)
        surface.blit(rotated, (self.x - rotated.get_width()//2, self.y - rotated.get_height()//2))

class ParticleSystem:
    def __init__(self):
        self.particles = []

    def emit(self, x, y, count=20, colors=None):
        if colors is None:
            colors = Theme.PARTICLE_COLORS
        for _ in range(count):
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(100, 400)
            vx = math.cos(angle) * speed
            vy = -abs(math.sin(angle)) * speed * 0.6
            color = random.choice(colors)
            size = random.randint(3, 7)
            lifetime = random.uniform(0.6, 1.5)
            self.particles.append(Particle(x, y, vx, vy, color, size, lifetime))

    def update(self, dt):
        self.particles = [p for p in self.particles if p.update(dt)]

    def draw(self, surface):
        for p in self.particles:
            p.draw(surface)

# ----------------------------------------------------------------------
# Board Logic
# ----------------------------------------------------------------------
class Board:
    def __init__(self):
        self.grid = [['' for _ in range(3)] for _ in range(3)]
        self.current_player = 'X'

    def reset(self):
        self.grid = [['' for _ in range(3)] for _ in range(3)]
        self.current_player = 'X'

    def make_move(self, row, col):
        if self.grid[row][col] != '':
            return False
        self.grid[row][col] = self.current_player
        self.current_player = 'O' if self.current_player == 'X' else 'X'
        return True

    def check_winner(self):
        lines = [
            [(0,0),(0,1),(0,2)], [(1,0),(1,1),(1,2)], [(2,0),(2,1),(2,2)],
            [(0,0),(1,0),(2,0)], [(0,1),(1,1),(2,1)], [(0,2),(1,2),(2,2)],
            [(0,0),(1,1),(2,2)], [(0,2),(1,1),(2,0)]
        ]
        for line in lines:
            a, b, c = line
            if self.grid[a[0]][a[1]] == self.grid[b[0]][b[1]] == self.grid[c[0]][c[1]] != '':
                return self.grid[a[0]][a[1]], line
        return None

    def is_full(self):
        return all(self.grid[r][c] != '' for r in range(3) for c in range(3))

    def is_draw(self):
        return self.is_full() and self.check_winner() is None

    def get_empty_cells(self):
        return [(r, c) for r in range(3) for c in range(3) if self.grid[r][c] == '']

# ----------------------------------------------------------------------
# AI with Minimax and Alpha-Beta Pruning
# ----------------------------------------------------------------------
class AI:
    def __init__(self, player='O'):
        self.player = player
        self.opponent = 'X' if player == 'O' else 'O'
        self.max_depth = 10  # Safety limit

    def get_best_move(self, board):
        """Public method to get the best move"""
        best_score = -math.inf
        best_move = None
        
        for r, c in board.get_empty_cells():
            # Try this move
            board.grid[r][c] = self.player
            score = self._minimax(board, 0, False, -math.inf, math.inf)
            board.grid[r][c] = ''  # Undo
            
            if score > best_score:
                best_score = score
                best_move = (r, c)
                
        return best_move

    def _evaluate(self, board):
        """Evaluate board state. Returns 1 for win, -1 for loss, 0 for draw"""
        winner = board.check_winner()
        if winner:
            return 1 if winner[0] == self.player else -1
        if board.is_full():
            return 0
        return None  # Game not over

    def _minimax(self, board, depth, is_maximizing, alpha, beta):
        # Check terminal state
        score = self._evaluate(board)
        if score is not None:
            return score
        
        # Depth limit for safety
        if depth >= self.max_depth:
            return 0

        if is_maximizing:
            max_eval = -math.inf
            for r, c in board.get_empty_cells():
                board.grid[r][c] = self.player
                eval_score = self._minimax(board, depth + 1, False, alpha, beta)
                board.grid[r][c] = ''
                max_eval = max(max_eval, eval_score)
                alpha = max(alpha, eval_score)
                if beta <= alpha:
                    break
            return max_eval
        else:
            min_eval = math.inf
            for r, c in board.get_empty_cells():
                board.grid[r][c] = self.opponent
                eval_score = self._minimax(board, depth + 1, True, alpha, beta)
                board.grid[r][c] = ''
                min_eval = min(min_eval, eval_score)
                beta = min(beta, eval_score)
                if beta <= alpha:
                    break
            return min_eval

# ----------------------------------------------------------------------
# Animation Manager
# ----------------------------------------------------------------------
class AnimationManager:
    def __init__(self):
        self.x_anims = {}  # (r,c) -> progress
        self.o_anims = {}
        self.win_line_progress = 0
        self.win_cells = []
        self.shake_duration = 0
        self.shake_intensity = 0
        self.button_scales = {}  # button_id -> current scale

    def start_x(self, row, col):
        self.x_anims[(row, col)] = 0

    def start_o(self, row, col):
        self.o_anims[(row, col)] = 0

    def start_win_line(self, cells):
        self.win_cells = cells
        self.win_line_progress = 0

    def start_shake(self, intensity=8, duration=0.4):
        self.shake_intensity = intensity
        self.shake_duration = duration

    def update(self, dt):
        speed = 3.5  # Animation speed
        
        # Update X animations
        for key in list(self.x_anims.keys()):
            self.x_anims[key] += dt * speed
            if self.x_anims[key] >= 1:
                self.x_anims[key] = 1
        
        # Update O animations
        for key in list(self.o_anims.keys()):
            self.o_anims[key] += dt * speed
            if self.o_anims[key] >= 1:
                self.o_anims[key] = 1
        
        # Win line animation
        if self.win_line_progress < 1:
            self.win_line_progress = min(1, self.win_line_progress + dt * speed * 0.8)
        
        # Shake decay
        if self.shake_duration > 0:
            self.shake_duration -= dt
            if self.shake_duration <= 0:
                self.shake_intensity = 0

    def get_shake(self):
        if self.shake_intensity > 0:
            intensity = self.shake_intensity * (self.shake_duration / 0.4)
            return (
                random.uniform(-intensity, intensity),
                random.uniform(-intensity, intensity)
            )
        return (0, 0)

    def get_x_progress(self, r, c):
        key = (r, c)
        if key in self.x_anims:
            return ease_out_back(self.x_anims[key])
        return 1

    def get_o_progress(self, r, c):
        key = (r, c)
        if key in self.o_anims:
            return ease_out_elastic(self.o_anims[key])
        return 1

# ----------------------------------------------------------------------
# UI Helper Functions
# ----------------------------------------------------------------------
def draw_rounded_rect(surface, color, rect, radius=15):
    pygame.draw.rect(surface, color, rect, border_radius=radius)

def draw_text(surface, text, x, y, size=32, color=Theme.TEXT, center=True, shadow=True):
    font = pygame.font.Font(None, size)
    if shadow:
        shadow_surf = font.render(text, True, (0, 0, 0))
        shadow_rect = shadow_surf.get_rect()
        if center:
            shadow_rect.center = (x + 2, y + 2)
        else:
            shadow_rect.topleft = (x + 2, y + 2)
        surface.blit(shadow_surf, shadow_rect)
    
    text_surf = font.render(text, True, color)
    text_rect = text_surf.get_rect()
    if center:
        text_rect.center = (x, y)
    else:
        text_rect.topleft = (x, y)
    surface.blit(text_surf, text_rect)

def draw_glow_text(surface, text, x, y, size=32, color=Theme.ACCENT):
    """Text with a colored glow effect"""
    font = pygame.font.Font(None, size)
    
    # Glow layers
    for offset in range(4, 0, -1):
        glow_surf = font.render(text, True, (*color, 40))
        glow_rect = glow_surf.get_rect(center=(x, y))
        for dx, dy in [(offset,0), (-offset,0), (0,offset), (0,-offset)]:
            surface.blit(glow_surf, (glow_rect.x + dx, glow_rect.y + dy))
    
    # Main text
    draw_text(surface, text, x, y, size, color, shadow=False)

# ----------------------------------------------------------------------
# Button Class
# ----------------------------------------------------------------------
class Button:
    def __init__(self, x, y, w, h, text, font_size=28):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.font_size = font_size
        self.hover = False
        self.click = False
        self.scale = 1.0
        self.target_scale = 1.0
        self.click_timer = 0

    def update(self, dt, mouse_pos):
        self.hover = self.rect.collidepoint(mouse_pos)
        
        # Smooth scale animation
        if self.click:
            self.target_scale = 0.93
            self.click_timer -= dt
            if self.click_timer <= 0:
                self.click = False
                self.target_scale = 1.0
        elif self.hover:
            self.target_scale = 1.05
        else:
            self.target_scale = 1.0
        
        # Smooth interpolation
        self.scale += (self.target_scale - self.scale) * min(1, dt * 15)

    def draw(self, surface):
        # Calculate scaled rect
        w = int(self.rect.width * self.scale)
        h = int(self.rect.height * self.scale)
        x = self.rect.centerx - w // 2
        y = self.rect.centery - h // 2
        
        # Shadow
        shadow_rect = (x + 4, y + 4, w, h)
        draw_rounded_rect(surface, (0, 0, 0, 80), shadow_rect, BUTTON_RADIUS)
        
        # Button body
        color = Theme.BUTTON_HOVER if (self.hover or self.click) else Theme.BUTTON
        draw_rounded_rect(surface, color, (x, y, w, h), BUTTON_RADIUS)
        
        # Border glow on hover
        if self.hover:
            pygame.draw.rect(surface, Theme.ACCENT, (x, y, w, h), 2, border_radius=BUTTON_RADIUS)
        
        # Text
        draw_text(surface, self.text, self.rect.centerx, self.rect.centery, 
                 self.font_size, Theme.TEXT if not self.hover else (255, 255, 255), shadow=False)

# ----------------------------------------------------------------------
# Game Class
# ----------------------------------------------------------------------
class Game:
    def __init__(self):
        self.scene = "menu"  # "menu" or "game"
        self.board = Board()
        self.ai = AI('O')
        self.anim = AnimationManager()
        self.particles = ParticleSystem()
        self.game_over = False
        self.winner = None
        self.win_cells = []
        self.paused = False
        self.ai_timer = 0
        self.ai_delay = 0.25  # Delay before AI moves
        
        # UI Elements
        self.play_button = Button(0, 0, 200, 60, "PLAY", 36)
        self.restart_button = Button(0, 0, 160, 50, "Play Again", 26)
        self.menu_button = Button(0, 0, 100, 40, "Menu", 24)
        self.pause_button = Button(0, 0, 80, 36, "⏸", 24)
        
        # Board positioning
        self.cell_size = 130
        self.board_offset_x = 0
        self.board_offset_y = 0
        
        # Sound
        self.sounds = SoundManager.create_sounds()
        self.music_channel = None
        if self.sounds.get("music"):
            self.music_channel = pygame.mixer.Channel(0)
            self.music_channel.play(self.sounds["music"], loops=-1)
            self.music_channel.set_volume(0.4)
        
        self.resize(WINDOW_WIDTH, WINDOW_HEIGHT)
        self.menu_bg_particles = ParticleSystem()
        self.menu_bg_timer = 0

    def resize(self, w, h):
        """Recalculate positions based on window size"""
        # Board size
        max_size = min(w - 80, h - 160)
        self.cell_size = max_size // 3
        board_size = self.cell_size * 3
        self.board_offset_x = (w - board_size) // 2
        self.board_offset_y = (h - board_size) // 2 + 20
        
        # Buttons
        self.play_button.rect.center = (w // 2, h // 2 + 20)
        self.restart_button.rect.center = (w // 2 - 90, h - 70)
        self.menu_button.rect.center = (w // 2 + 90, h - 70)
        self.pause_button.rect.topright = (w - 20, 20)

    def handle_click(self, pos):
        if self.scene == "menu":
            if self.play_button.rect.collidepoint(pos):
                self.start_game()
                self.sounds["click"].play()
                self.play_button.click = True
                self.play_button.click_timer = 0.1
                
        elif self.scene == "game":
            if self.pause_button.rect.collidepoint(pos):
                self.paused = not self.paused
                self.pause_button.click = True
                self.pause_button.click_timer = 0.1
                self.sounds["click"].play()
                return
                
            if self.game_over:
                if self.restart_button.rect.collidepoint(pos):
                    self.restart()
                    self.sounds["click"].play()
                elif self.menu_button.rect.collidepoint(pos):
                    self.scene = "menu"
                    self.game_over = False
                    self.sounds["click"].play()
                return
            
            if self.paused:
                return
            
            # Board click
            if self.board.current_player == 'X':
                col = (pos[0] - self.board_offset_x) // self.cell_size
                row = (pos[1] - self.board_offset_y) // self.cell_size
                
                if 0 <= row < 3 and 0 <= col < 3:
                    if self.board.grid[row][col] == '':
                        self.make_move(row, col)

    def make_move(self, row, col):
        if self.board.make_move(row, col):
            if self.board.grid[row][col] == 'X':
                self.anim.start_x(row, col)
                self.sounds["place_x"].play()
            else:
                self.anim.start_o(row, col)
                self.sounds["place_o"].play()
            self.check_game_end()

    def check_game_end(self):
        result = self.board.check_winner()
        if result:
            self.game_over = True
            self.winner, self.win_cells = result
            self.anim.start_win_line(self.win_cells)
            
            if self.winner == 'X':
                self.anim.start_shake(10, 0.5)
                # Emit particles from center
                cx = self.board_offset_x + self.cell_size * 1.5
                cy = self.board_offset_y + self.cell_size * 1.5
                self.particles.emit(cx, cy, 40, Theme.PARTICLE_COLORS)
                self.sounds["win"].play()
            else:
                self.sounds["lose"].play()
        elif self.board.is_draw():
            self.game_over = True
            self.sounds["draw"].play()

    def start_game(self):
        self.scene = "game"
        self.board.reset()
        self.game_over = False
        self.winner = None
        self.win_cells = []
        self.paused = False
        self.anim = AnimationManager()
        self.particles = ParticleSystem()
        self.ai_timer = 0

    def restart(self):
        self.start_game()
        self.restart_button.click = True
        self.restart_button.click_timer = 0.1

    def update(self, dt):
        # Update animations
        self.anim.update(dt)
        self.particles.update(dt)
        
        # Update menu particles
        self.menu_bg_particles.update(dt)
        self.menu_bg_timer += dt
        if self.menu_bg_timer > 0.15:
            self.menu_bg_timer = 0
            self.menu_bg_particles.emit(
                random.randint(0, pygame.display.get_surface().get_width()),
                -10, 1, [(100, 100, 120)]
            )
        
        # Update buttons
        mouse_pos = pygame.mouse.get_pos()
        self.play_button.update(dt, mouse_pos)
        self.restart_button.update(dt, mouse_pos)
        self.menu_button.update(dt, mouse_pos)
        self.pause_button.update(dt, mouse_pos)
        
        # AI move
        if (self.scene == "game" and 
            not self.paused and 
            not self.game_over and 
            self.board.current_player == 'O'):
            self.ai_timer += dt
            if self.ai_timer >= self.ai_delay:
                self.ai_timer = 0
                move = self.ai.get_best_move(self.board)
                if move:
                    self.make_move(move[0], move[1])

    def draw(self, surface):
        if self.scene == "menu":
            self.draw_menu(surface)
        else:
            self.draw_game(surface)

    def draw_menu(self, surface):
        surface.fill(Theme.BG)
        
        # Background particles
        self.menu_bg_particles.draw(surface)
        
        # Title
        w = surface.get_width()
        h = surface.get_height()
        
        # Animated title glow
        glow_intensity = (math.sin(pygame.time.get_ticks() * 0.002) + 1) * 0.3
        title_color = tuple(int(Theme.ACCENT[i] + (Theme.ACCENT_GLOW[i] - Theme.ACCENT[i]) * glow_intensity) 
                          for i in range(3))
        
        draw_glow_text(surface, "TIC TAC TOE", w // 2, h // 2 - 80, 72, title_color)
        draw_text(surface, "vs AI", w // 2, h // 2 - 30, 28, Theme.TEXT_DIM)
        
        # Play button
        self.play_button.draw(surface)

    def draw_game(self, surface):
        surface.fill(Theme.BG)
        
        # Apply shake
        shake_x, shake_y = self.anim.get_shake()
        board_surface = pygame.Surface((self.cell_size * 3 + 20, self.cell_size * 3 + 20), pygame.SRCALPHA)
        
        # Board background
        draw_rounded_rect(board_surface, Theme.BOARD_BG, 
                         (10, 10, self.cell_size * 3, self.cell_size * 3), 20)
        
        # Grid lines
        for i in range(1, 3):
            # Vertical
            x = 10 + i * self.cell_size
            pygame.draw.line(board_surface, Theme.GRID, (x, 10), (x, 10 + 3 * self.cell_size), GRID_THICKNESS)
            # Horizontal
            y = 10 + i * self.cell_size
            pygame.draw.line(board_surface, Theme.GRID, (10, y), (10 + 3 * self.cell_size, y), GRID_THICKNESS)
        
        # Draw marks
        for r in range(3):
            for c in range(3):
                cx = 10 + c * self.cell_size + self.cell_size // 2
                cy = 10 + r * self.cell_size + self.cell_size // 2
                mark = self.board.grid[r][c]
                
                if mark == 'X':
                    self.draw_x(board_surface, cx, cy, self.anim.get_x_progress(r, c))
                elif mark == 'O':
                    self.draw_o(board_surface, cx, cy, self.anim.get_o_progress(r, c))
        
        # Win line
        if self.win_cells and self.anim.win_line_progress > 0:
            self.draw_win_line(board_surface)
        
        # Blit board with shake
        surface.blit(board_surface, (self.board_offset_x - 10 + shake_x, self.board_offset_y - 10 + shake_y))
        
        # Hover effect
        if not self.game_over and not self.paused and self.board.current_player == 'X':
            mouse_x, mouse_y = pygame.mouse.get_pos()
            col = (mouse_x - self.board_offset_x) // self.cell_size
            row = (mouse_y - self.board_offset_y) // self.cell_size
            
            if 0 <= row < 3 and 0 <= col < 3 and self.board.grid[row][col] == '':
                hover_x = self.board_offset_x + col * self.cell_size + 5
                hover_y = self.board_offset_y + row * self.cell_size + 5
                hover_size = self.cell_size - 10
                
                s = pygame.Surface((hover_size, hover_size), pygame.SRCALPHA)
                pygame.draw.rect(s, (*Theme.ACCENT, 30), (0, 0, hover_size, hover_size), border_radius=10)
                surface.blit(s, (hover_x, hover_y))
        
        # Particles
        self.particles.draw(surface)
        
        # UI
        w = surface.get_width()
        
        # Status text
        if not self.game_over:
            status = "Your turn" if self.board.current_player == 'X' else "AI thinking..."
            draw_text(surface, status, w // 2, 35, 32, Theme.TEXT)
        else:
            if self.winner:
                msg = "🎉 You Win! 🎉" if self.winner == 'X' else "AI Wins!"
                color = Theme.WIN_LINE if self.winner == 'X' else Theme.O_COLOR
            else:
                msg = "It's a Draw!"
                color = Theme.TEXT_DIM
            draw_glow_text(surface, msg, w // 2, 35, 36, color)
        
        # Buttons
        self.pause_button.text = "⏸" if not self.paused else "▶"
        self.pause_button.draw(surface)
        
        if self.game_over:
            self.restart_button.draw(surface)
            self.menu_button.draw(surface)

    def draw_x(self, surface, cx, cy, progress):
        """Draw X with two-stroke animation"""
        size = self.cell_size * 0.35
        progress = max(0, min(1, progress))
        
        # First line
        if progress <= 0.5:
            t = progress * 2
            x1 = cx - size + size * 2 * t
            y1 = cy - size + size * 2 * t
            pygame.draw.line(surface, Theme.X_COLOR, (cx - size, cy - size), (x1, y1), LINE_WIDTH)
        else:
            # Full first line
            pygame.draw.line(surface, Theme.X_COLOR, (cx - size, cy - size), 
                           (cx + size, cy + size), LINE_WIDTH)
            # Second line
            t = (progress - 0.5) * 2
            x2 = cx + size - size * 2 * t
            y2 = cy - size + size * 2 * t
            pygame.draw.line(surface, Theme.X_COLOR, (cx + size, cy - size), (x2, y2), LINE_WIDTH)

    def draw_o(self, surface, cx, cy, progress):
        """Draw O with circle animation"""
        radius = int(self.cell_size * 0.35)
        progress = max(0, min(1, progress))
        
        if progress < 1:
            end_angle = 2 * math.pi * progress
            rect = (cx - radius, cy - radius, radius * 2, radius * 2)
            # Draw arc with anti-aliasing approximation
            for i in range(3):
                r = LINE_WIDTH - i * 3
                if r > 0:
                    pygame.draw.arc(surface, Theme.O_COLOR, rect, 0, end_angle, max(1, r))
        else:
            # Full circle with slight glow
            for i in range(3):
                pygame.draw.circle(surface, Theme.O_COLOR, (cx, cy), radius + i, 1)
            pygame.draw.circle(surface, Theme.O_COLOR, (cx, cy), radius, LINE_WIDTH)

    def draw_win_line(self, surface):
        """Animated winning line sweep"""
        if not self.win_cells:
            return
        
        start_cell = self.win_cells[0]
        end_cell = self.win_cells[-1]
        
        start_x = 10 + start_cell[1] * self.cell_size + self.cell_size // 2
        start_y = 10 + start_cell[0] * self.cell_size + self.cell_size // 2
        end_x = 10 + end_cell[1] * self.cell_size + self.cell_size // 2
        end_y = 10 + end_cell[0] * self.cell_size + self.cell_size // 2
        
        progress = ease_in_out_cubic(self.anim.win_line_progress)
        current_x = lerp(start_x, end_x, progress)
        current_y = lerp(start_y, end_y, progress)
        
        # Glow effect
        for i in range(3, 0, -1):
            alpha = 100 - i * 20
            color = (*Theme.WIN_LINE, alpha)
            pygame.draw.line(surface, color, (start_x, start_y), (current_x, current_y), LINE_WIDTH + i * 2)
        
        # Main line
        pygame.draw.line(surface, Theme.WIN_LINE, (start_x, start_y), (current_x, current_y), LINE_WIDTH)

# ----------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------
def main():
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.RESIZABLE)
    pygame.display.set_caption("Tic Tac Toe – vs AI")
    clock = pygame.time.Clock()
    
    game = Game()
    running = True
    
    while running:
        dt = clock.tick(FPS) / 1000.0
        dt = min(dt, 0.05)  # Cap delta time
        
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.VIDEORESIZE:
                game.resize(event.w, event.h)
                screen = pygame.display.set_mode((event.w, event.h), pygame.RESIZABLE)
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r and game.scene == "game":
                    game.restart()
                elif event.key == pygame.K_ESCAPE:
                    if game.scene == "game":
                        game.paused = not game.paused
                elif event.key == pygame.K_m and game.scene == "game" and game.game_over:
                    game.scene = "menu"
                    game.game_over = False
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    game.handle_click(event.pos)
        
        game.update(dt)
        game.draw(screen)
        pygame.display.flip()
    
    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()

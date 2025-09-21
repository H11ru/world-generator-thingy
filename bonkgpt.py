import pygame
import sys
import random
import math
from collections import defaultdict

# Add noise functions before the terrain types
def hex_hash(q, r, seed=0):
    """Hash function for hex coordinates"""
    return hash((seed, q, r)) % (2**32)

def hex_gradient(q, r, seed=0):
    """Generate a pseudo-random gradient vector for hex coordinates"""
    h = hex_hash(q, r, seed)
    blorp_random = random.Random() 
    blorp_random.seed(h) # once again, avoid seeding the other random
    angle = blorp_random.random() * 2 * math.pi
    return math.cos(angle), math.sin(angle)

def hex_interpolate(a, b, t):
    """Smooth interpolation between a and b"""
    return a + t * t * (3.0 - 2.0 * t) * (b - a)

def hex_noise(x, y, seed=0):
    """Hexagonal Perlin-style noise"""
    # Convert to hex grid coordinates
    # Using proper hex-to-axial conversion
    q = (math.sqrt(3)/3 * x - 1./3 * y)
    r = (2./3 * y)
    
    # Get the hex cell we're in
    q0, r0 = math.floor(q), math.floor(r)
    q1, r1 = q0 + 1, r0 + 1
    
    # Get fractional parts
    dx, dy = q - q0, r - r0
    
    # Get gradients at the 4 corners (treating hex like square for now)
    g00 = hex_gradient(int(q0), int(r0), seed)
    g10 = hex_gradient(int(q1), int(r0), seed)
    g01 = hex_gradient(int(q0), int(r1), seed)
    g11 = hex_gradient(int(q1), int(r1), seed)
    
    # Calculate dot products
    n00 = g00[0] * dx + g00[1] * dy
    n10 = g10[0] * (dx - 1) + g10[1] * dy
    n01 = g01[0] * dx + g01[1] * (dy - 1)
    n11 = g11[0] * (dx - 1) + g11[1] * (dy - 1)
    
    # Interpolate
    nx0 = hex_interpolate(n00, n10, dx)
    nx1 = hex_interpolate(n01, n11, dx)
    return hex_interpolate(nx0, nx1, dy)

def multi_octave_hex_noise(x, y, octaves=4, persistence=0.5, scale=0.1, seed=0):
    """Multi-octave hexagonal noise"""
    value = 0
    amplitude = 1
    frequency = scale
    max_value = 0
    
    for i in range(octaves):
        value += hex_noise(x * frequency, y * frequency, seed + i) * amplitude
        max_value += amplitude
        amplitude *= persistence
        frequency *= 2
    
    return value / max_value


# Terrain types
SPAWN = "Landing Site"
PLATEAU = "Plateau"
REGOLITH = "Regolith"
CLIFF = "Cliff"
CRATERS = "Craters"
BADLANDS = "Rough Badlands"
MOUNTAINS = "Mountains"
METHANE = "Methane"
MINERALS = "Mineral Deposit" # fun fact: the okre says that htese are here because the rock under the minerals melted and sunk
EWALL = "-.. . -. .. . -.."

lore = """
ur on mars or something i guess
actually u8hh

oka y

so its Bonk-3b

your lander ship disintegrated when touching the ground so uhh

build stuff


anyway the mineral deposits are because the rock under them melted and sank and the minerals floated to the top"""


class ProceduralHexGrid:
    def __init__(self, seed=None):
        self.grid = {}  # Only stores generated tiles
        self.tile_textures = {}  # Store texture variant and rotation for each tile 🌀🍎
        self.seed = seed or random.randint(0, 999999)
        
    def _generate_tile(self, q, r):
        """Generate a tile using hexagonal noise"""
        # Convert hex coordinates to world position for noise
        world_x = q + 0.5 * r
        world_y = r * math.sqrt(3) / 2
        
        # Get noise values for different terrain types
        S = 5
        elevation = multi_octave_hex_noise(world_x, world_y, octaves=4, scale=0.05*S, seed=self.seed)
        temperature = multi_octave_hex_noise(world_x, world_y, octaves=3, scale=0.03*S, seed=self.seed + 1000)
        moisture = multi_octave_hex_noise(world_x, world_y, octaves=3, scale=0.04*S, seed=self.seed + 2000)
        
        # convert -0.5 to 0.5 range to 0 to 1 range
        elevation = (elevation*1.2 + 0.5)
        moisture = (moisture*1.2 + 0.5)

        # Distance-based falloff
        distance = abs(q) + abs(r) + abs(-q-r)
        distance_factor = min(1.0, distance / 50.0)  # Gradual falloff
        if distance > 500:
            return EWALL
        # Combine noise values for terrain selection
        if distance < 2:
            return SPAWN
        
        if distance < 8:
            # safe
            if random.randint(1, 6) == 6:
                return MINERALS
            if elevation < 0.5:
                return REGOLITH
            return PLATEAU

        # meteors, are unpredictable. duh. so they will be anywhere not close to spawn and ignore all noise maps
        if (rng:=random.random()) < 0.01 and distance > 5:
            #print("DEBUG: placed  crater at   ", q, r, "because the rng rolled ", rng, "< 0.01")
            return CRATERS
        # the idea is that each biome has bounds for it to spawn
        # and a lower distance factor causes the bounds to get pushed away from 0.5, causing plateaus to spawn mroe
        # basic logic first
        if elevation < 0.3:
            return METHANE
        elif elevation > 0.8:
            if elevation > 0.9:
                return MOUNTAINS
            return CLIFF
        elif elevation > 0.6:
            # badlands or cliff
            if moisture < 0.6:
                return BADLANDS
            return CLIFF
        elif elevation > 0.4:
            # plateau or regolith
            if moisture > 0.6:
                return PLATEAU
            return REGOLITH
        else:
            if random.random() < 0.05:
                return MINERALS # minerals are also random
            # low elevation
            if moisture < 0.4:
                return REGOLITH
            return METHANE # random methane lakes
        
        
    def _generate_tile_texture(self, q, r):
        """Generate texture variant and rotation for a tile (deterministic) 🌀🍎"""
        # Use coordinate hash for deterministic texture selection
        coord_hash = hex_hash(q, r, self.seed + 9999)
        random_tileler = random.Random() # avoid seeding the other random
        random_tileler.seed(coord_hash)
        
        texture_variant = random_tileler.randint(0, 2)  # 0, 1, or 2 (three variants) 🌀🍎
        texture_rotation = random_tileler.choice([0, 60, 120, 180, 240, 300])  # Hex-friendly rotations 🌀🍎
        
        return texture_variant, texture_rotation
        
    def __getitem__(self, coords):
        """Get tile, generating it if it doesn't exist"""
        q, r = coords
        
        if coords not in self.grid:
            # Generate the tile on first access
            self.grid[coords] = self._generate_tile(q, r)
            self.tile_textures[coords] = self._generate_tile_texture(q, r)  # 🌀🍎 JUICE! 🌀🍎
            #print(f"Generated {self.grid[coords]} at ({q}, {r})")
        
        return self.grid[coords]
    
    def get_tile_texture(self, coords):
        """Get texture info for a tile 🌀🍎"""
        if coords not in self.tile_textures:
            # Ensure tile is generated first
            _ = self[coords]
        return self.tile_textures[coords]
    
    def __setitem__(self, coords, value):
        """Manually set a tile (for player modifications)"""
        self.grid[coords] = value
    
    def get_neighbors(self, q, r):
        """Get neighboring coordinates"""
        directions = [(1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1)]
        return [(q + dq, r + dr) for dq, dr in directions]
    
    def get_neighbor_tiles(self, q, r):
        """Get neighboring tiles (generates them if needed)"""
        return [(nq, nr, self[(nq, nr)]) for nq, nr in self.get_neighbors(q, r)]
    
    def explore_area(self, center_q, center_r, radius):
        """Pre-generate an area around a point"""
        generated = []
        for ring_radius in range(radius + 1):
            for q, r in self._get_ring(center_q, center_r, ring_radius):
                tile = self[(q, r)]  # This triggers generation
                generated.append((q, r, tile))
        return generated
    
    def _get_ring(self, center_q, center_r, radius):
        """Get coordinates in a ring around center"""
        if radius == 0:
            return [(center_q, center_r)]
        
        results = []
        # Start at top-right corner of the ring
        q, r = center_q + radius, center_r - radius
        
        # The 6 directions to walk around a hex ring
        directions = [(-1, 0), (-1, 1), (0, 1), (1, 0), (1, -1), (0, -1)]
        
        for direction in directions:
            for _ in range(radius):
                results.append((q, r))
                q += direction[0]
                r += direction[1]
        
        return results

    
    def get_generated_count(self):
        """How many tiles have been generated so far"""
        return len(self.grid)
    
    def get_generated_tiles(self):
        """Get all generated tile coordinates and types"""
        return list(self.grid.items())

# Example usage
class Player:
    def __init__(self, start_q=0, start_r=0):
        self.q = start_q
        self.r = start_r
        self.move_cooldown = 0  # Movement delay based on terrain
        self.max_cooldown = {
            SPAWN: 20,        # Fast on landing site
            PLATEAU: 32,      # Normal speed on solid ground
            REGOLITH: 40,    # Slightly slower on loose material
            CLIFF: 80,       # SLOW on cliff faces - dangerous!
            CRATERS: 60,     # Slower navigating around crater edges
            BADLANDS: 72,    # Rocky terrain slows you down
            MOUNTAINS: 999,  # IMPASSABLE - too steep!
            METHANE: 999,    # IMPASSABLE - you'll suffocate!
            MINERALS: 48,    # Slightly slower on mineral deposits
            EWALL: 999       # DENIED
        }
        
    def can_move_to(self, q, r, world):
        """Check if player can move to this hex"""
        terrain = world[(q, r)]
        return self.max_cooldown.get(terrain, 999) < 999
    
    def try_move(self, dq, dr, world):
        """Try to move by offset, respecting terrain and cooldown"""
        if self.move_cooldown > 0:
            return False  # Still cooling down from last move
            
        new_q, new_r = self.q + dq, self.r + dr
        
        if self.can_move_to(new_q, new_r, world):
            # Valid move!
            self.q, self.r = new_q, new_r
            terrain = world[(new_q, new_r)]
            self.move_cooldown = self.max_cooldown.get(terrain, 10)
            return True
        return False
    
    def update(self):
        """Update player state each frame"""
        if self.move_cooldown > 0:
            self.move_cooldown -= 1
    
    def get_pixel_pos(self, origin):
        """Get player's screen position"""
        return hex_to_pixel(self.q, self.r, TILE_SIZE, origin)

# Add movement direction constants
HEX_DIRECTIONS = [
    (1, 0),   # East
    (1, -1),  # Northeast  
    (0, -1),  # Northwest
    (-1, 0),  # West
    (-1, 1),  # Southwest
    (0, 1)    # Southeast
]

# whip up a fast visualizer for this with a color key in te top left and moving with WASD
# Pygame setup
pygame.init()
WIDTH, HEIGHT = 900, 700
TILE_SIZE = 40
FONT = pygame.font.SysFont("consolas", 18)
real_screen = pygame.display.set_mode((WIDTH, HEIGHT), 0, 0, 0, 1)
screen = pygame.Surface((WIDTH, HEIGHT))
pygame.display.set_caption("Procedural Hex Grid Visualizer")

TERRAIN_COLORS = {
    SPAWN: (255, 255, 100),      # Bright landing beacon
    PLATEAU: (180, 100, 80),       # Reddish plateau
    REGOLITH: (120, 80, 60),       # Dark regolith
    CLIFF: (160, 120, 100),      # Lighter cliff faces
    CRATERS: (80, 60, 120),        # Dark crater shadows
    BADLANDS: (200, 140, 100),     # Classic Mars red
    MOUNTAINS: (140, 140, 140),  # Rocky peaks
    METHANE: (60, 120, 180),       # Methane blue
    MINERALS: (180, 100, 40),   # Molten orange-red
    EWALL: (255, 0, 255),        # Keep the scary magenta
}



def hex_to_pixel(q, r, size, origin):
    x = size * (math.sqrt(3) * q + math.sqrt(3)/2 * r) + origin[0]  # Pointy-top formula
    y = size * (3/2 * r) + origin[1]
    return int(x), int(y)





def draw_hex(surface, color, pos, size, width=0):
    if color == (255, 0, 255):
        if random.randint(1, 2) == 1: color = (0, 0, 0)
    x, y = pos
    points = []
    hex_radius = size #* 0.866  # Slightly smaller for no gaps
    for i in range(6):
        angle = math.pi / 3 * i + math.pi / 6  # Pointy-top orientation
        dx = hex_radius * math.cos(angle)
        dy = hex_radius * math.sin(angle)
        points.append((x + dx, y + dy))
    if not pygame.key.get_pressed()[pygame.K_F1]:
        pygame.draw.polygon(surface, color, points, width)
        # hide seam
        pygame.draw.polygon(surface, (20, 20, 30), points, 2)
    else:
        # debug
        # draw a random line inside the hex
        pygame.draw.line(surface, (255, 0, 0), (x, y), (x + random.randint(-size//2, size//2), y + random.randint(-size//2, size//2)), 2)


def pixel_to_hex(pixel_x, pixel_y, size, origin):
    """Convert pixel coordinates back to hex coordinates"""
    x = (pixel_x - origin[0]) / size
    y = (pixel_y - origin[1]) / size
    
    # Convert from pixel to axial coordinates (reverse of hex_to_pixel)
    r = y * (2/3)
    q = (x - math.sqrt(3)/2 * r) / math.sqrt(3)
    
    # Round to nearest hex
    return round(q), round(r)

def draw_debug_info(surface, font, mouse_pos, center_q, center_r, origin, player):
    """Show debug info for hex under mouse and player state"""
    if mouse_pos:
        # Convert mouse position to hex coordinates
        hex_q, hex_r = pixel_to_hex(mouse_pos[0], mouse_pos[1], TILE_SIZE, origin)
        world_q, world_r = hex_q, hex_r
        
        # Check if this hex exists in the grid
        exists_in_grid = (world_q, world_r) in world.grid
        tile_type = world.grid.get((world_q, world_r), "NOT GENERATED")
        
        # Show debug text
        debug_lines = [
            f"Mouse: ({mouse_pos[0]}, {mouse_pos[1]})",
            f"Hex: ({world_q}, {world_r})",
            f"Exists: {exists_in_grid}",
            f"Type: {tile_type}",
            f"Player: ({player.q}, {player.r})",
            f"Cooldown: {player.move_cooldown}",
            f"Current terrain: {world[(player.q, player.r)]}"
        ]
        
        y_offset = HEIGHT - 180
        for line in debug_lines:
            text = font.render(line, True, (255, 255, 255))
            surface.blit(text, (10, y_offset))
            y_offset += 25

def draw_color_key(surface, font):
    x, y = 10, 10
    for terrain, color in TERRAIN_COLORS.items():
        pygame.draw.rect(surface, color, (x, y, 24, 24))
        label = font.render(terrain, True, (255, 255, 255))
        surface.blit(label, (x + 30, y + 2))
        y += 28

# Load texture images 🎨✨
TEXTURE_IMAGES = {}

def load_terrain_textures():
    """Load all terrain texture variants from PNG files"""
    global TEXTURE_IMAGES
    
    terrain_names = {
        SPAWN: "spawn",
        PLATEAU: "plateau", 
        REGOLITH: "regolith",
        CLIFF: "cliff",
        CRATERS: "crater",
        BADLANDS: "badlands", 
        MOUNTAINS: "mountains",
        METHANE: "methane",
        MINERALS: "minerals"
    }
    
    for terrain, filename in terrain_names.items():
        TEXTURE_IMAGES[terrain] = []
        for variant in range(3):  # 0, 1, 2
            try:
                image_path = f"{filename}_{variant}.png" if not filename.startswith("spawn") else "spawn.png"
                texture = pygame.image.load(image_path).convert()
                texture.set_colorkey((84, 40, 127))  # Weird transparency
                TEXTURE_IMAGES[terrain].append(texture)
                print(f"Loaded {image_path}")
            except FileNotFoundError:
                print(f"pls make {image_path}")

def draw_hex_with_texture(surface, color, pos, size, texture_variant, texture_rotation, terrain_type, width=0):
    """Draw a hex with loaded texture variant and rotation 🎨✨"""
    if color == (255, 0, 255):
        if random.randint(1, 2) == 1: color = (0, 0, 0)
    
    x, y = pos
    points = []
    hex_radius = size
    
    # Calculate hex points
    for i in range(6):
        angle = math.pi / 3 * i + math.pi / 6  # Pointy-top orientation
        dx = hex_radius * math.cos(angle)
        dy = hex_radius * math.sin(angle)
        points.append((x + dx, y + dy))
    
    if not pygame.key.get_pressed()[pygame.K_F1]:
        # Draw base hex 🌀🍎
        #pygame.draw.polygon(surface, color, points, width)
        
        # Draw texture if available 🎨
        if terrain_type in TEXTURE_IMAGES and len(TEXTURE_IMAGES[terrain_type]) > texture_variant:
            texture = TEXTURE_IMAGES[terrain_type][texture_variant]
            
            # Rotate texture
            rotated_texture = pygame.transform.rotate(texture, texture_rotation)
            
            # Center the texture on the hex
            texture_rect = rotated_texture.get_rect(center=(x, y))
            surface.blit(rotated_texture, texture_rect)
        else:
            if terrain_type == EWALL:
                # FLICKEEEEEEEEEEEEEEEEEEE
                x += random.randint(-11,11)
                y += random.randint(-11,11)
                if random.randint(1, 4) == 2: texture_variant = random.randint(0,2)
            # Fallback to old placeholder patterns if no texture loaded
            if texture_variant == 0:
                # Variant 0: Small dots 🌀🍎
                for i in range(3):
                    dot_angle = math.radians(texture_rotation + i * 120)
                    dot_x = x + (size * 0.3) * math.cos(dot_angle)
                    dot_y = y + (size * 0.3) * math.sin(dot_angle)
                    darker_color = tuple(max(0, c - 30) for c in color)
                    pygame.draw.circle(surface, darker_color, (int(dot_x), int(dot_y)), 3)
            
            elif texture_variant == 1:
                # Variant 1: Lines 🌀🍎
                for i in range(2):
                    line_angle = math.radians(texture_rotation + i * 60)
                    start_x = x + (size * 0.2) * math.cos(line_angle)
                    start_y = y + (size * 0.2) * math.sin(line_angle)
                    end_x = x + (size * 0.6) * math.cos(line_angle)
                    end_y = y + (size * 0.6) * math.sin(line_angle)
                    darker_color = tuple(max(0, c - 40) for c in color)
                    pygame.draw.line(surface, darker_color, 
                                   (int(start_x), int(start_y)), (int(end_x), int(end_y)), 2)
            
            elif texture_variant == 2:
                # Variant 2: Ring 🌀🍎
                darker_color = tuple(max(0, c - 25) for c in color)
                pygame.draw.circle(surface, darker_color, (int(x), int(y)), int(size * 0.4), 2)
        
        # Hide seam
        pygame.draw.polygon(surface, (20, 20, 30), points, 3)
    else:
        # Debug mode
        pygame.draw.line(surface, (255, 0, 0), (x, y), 
                        (x + random.randint(-size//2, size//2), y + random.randint(-size//2, size//2)), 2)

# Camera state - now with acceleration
camera_x, camera_y = 0.0, 0.0  # Pixel-based camera position
camera_vel_x, camera_vel_y = 0.0, 0.0  # Camera velocity
CAMERA_ACCELERATION = 0.05  # How fast camera speeds up
CAMERA_MAX_SPEED = 8.0     # Maximum camera speed
CAMERA_FRICTION = 0.95     # How much velocity decays when not pressing keys

clock = pygame.time.Clock()
running = True

# Load textures after pygame is initialized
load_terrain_textures()
void = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
void.fill((15,0,15,15))
for i in range(200):
    pygame.draw.circle(void, (255,255,255,35), (random.randint(0, WIDTH), random.randint(0, HEIGHT)), random.randint(1,2))

world = ProceduralHexGrid(seed=6942)
player = Player(0, 0)  # Start at spawn (0, 0)

zxc = 0

while running:
    # Event handling
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        if event.type == pygame.KEYDOWN:
            if event.key in [pygame.K_z, pygame.K_x, pygame.K_c]:
                zxc += 1
                
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                # is tihs tile adjacent to player
                mouse_pos = pygame.mouse.get_pos()
                hex_q, hex_r = pixel_to_hex(mouse_pos[0], mouse_pos[1], TILE_SIZE, (WIDTH // 2 - camera_x, HEIGHT // 2 - camera_y))
                if (hex_q, hex_r) in world.get_neighbors(player.q, player.r):
                    # player goes trher
                    if player.move_cooldown == 0:
                        player.try_move(hex_q - player.q, hex_r - player.r, world)

    # WASD movement - smooth acceleration-based movement
    keys = pygame.key.get_pressed()
    target_vel_x, target_vel_y = 0.0, 0.0

    # Calculate target velocity based on input
    if keys[pygame.K_a]:
        target_vel_x += -CAMERA_MAX_SPEED * (3 if keys[pygame.K_LSHIFT] else 1)
    if keys[pygame.K_d]:
        target_vel_x += CAMERA_MAX_SPEED * (3 if keys[pygame.K_LSHIFT] else 1)
    if keys[pygame.K_w]:
        target_vel_y += -CAMERA_MAX_SPEED * (3 if keys[pygame.K_LSHIFT] else 1)
    if keys[pygame.K_s]:
        target_vel_y += CAMERA_MAX_SPEED * (3 if keys[pygame.K_LSHIFT] else 1)

    # Smoothly accelerate toward target velocity
    camera_vel_x += (target_vel_x - camera_vel_x) * CAMERA_ACCELERATION
    camera_vel_y += (target_vel_y - camera_vel_y) * CAMERA_ACCELERATION

    # Apply friction when no input
    if target_vel_x == 0:
        camera_vel_x *= CAMERA_FRICTION
    if target_vel_y == 0:
        camera_vel_y *= CAMERA_FRICTION
    zxc /= 1.01

    if abs(camera_vel_x) < .1:
        camera_vel_x = 0
    if abs(camera_vel_y) < .1:
        camera_vel_y = 0
    if target_vel_x == 0 and abs(camera_vel_x) < 1:
        camera_vel_x = 0
    if target_vel_y == 0 and abs(camera_vel_y) < 1:
        camera_vel_y = 0 # miore strict when notholding

    # Update camera position
    camera_x += camera_vel_x
    camera_y += camera_vel_y

    camera_x, camera_y = round(camera_x), round(camera_y)  # Keep as integers for pixel-perfect rendering (round is better than int)

    # funny effect
    screen.blit(void, (0,0))

    # Calculate origin with smooth camera offset
    origin = (WIDTH // 2 - camera_x, HEIGHT // 2 - camera_y)
    
    # Convert camera position to hex coordinates for world generation
    center_hex_q, center_hex_r = pixel_to_hex(WIDTH // 2, HEIGHT // 2, TILE_SIZE, (WIDTH // 2 - camera_x, HEIGHT // 2 - camera_y))
    
    # Draw visible hexes - generate larger area but only draw visible ones
    radius = 10  # Generate more to avoid seams
    visible_tiles = world.explore_area(center_hex_q, center_hex_r, radius)
    
    # Mouse handling
    mouse_pos = pygame.mouse.get_pos()
    hex_q, hex_r = pixel_to_hex(mouse_pos[0], mouse_pos[1], TILE_SIZE, origin)
    
    hexes_drawn = 0  # Debug counter
    
    for q, r, terrain in visible_tiles:
        color = TERRAIN_COLORS.get(terrain, (255, 255, 255))
        texture_variant, texture_rotation = world.get_tile_texture((q, r))  # 🌀🍎 GET THE JUICE 🌀🍎
        px, py = hex_to_pixel(q, r, TILE_SIZE, origin)
        
        # Better culling - check if hex is actually visible with larger margin
        hex_size = TILE_SIZE * 1.2  # Account for hex shape extending beyond center
        if (-hex_size <= px <= WIDTH + hex_size and 
            -hex_size <= py <= HEIGHT + hex_size):
            
            draw_hex_with_texture(screen, color, (px, py), TILE_SIZE, texture_variant, texture_rotation, terrain, 0)  # 🎨 TEXTURE JUICE! 🎨
            hexes_drawn += 1
            
            if (q, r) == (hex_q, hex_r):
                pygame.draw.circle(screen, (255, 0, 0) if not player.move_cooldown == 0 else (0, 255, 0), (px, py), 5)
                beetdash = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                pygame.draw.circle(beetdash, (0, 255, 0) if player.move_cooldown == 0 else (0, 255, 0, 127), (px, py), player.move_cooldown // 5 + 5, 2)
                screen.blit(beetdash, (0,0))

    # Player movement with IJKL keys (since WASD is camera)
    if keys[pygame.K_i] and player.move_cooldown == 0:  # North-ish
        player.try_move(0, -1, world)
    if keys[pygame.K_k] and player.move_cooldown == 0:  # South-ish  
        player.try_move(0, 1, world)
    if keys[pygame.K_j] and player.move_cooldown == 0:  # West
        player.try_move(-1, 0, world)
    if keys[pygame.K_l] and player.move_cooldown == 0:  # East
        player.try_move(1, 0, world)
    if keys[pygame.K_u] and player.move_cooldown == 0:  # Northwest
        player.try_move(-1, 1, world)
    if keys[pygame.K_o] and player.move_cooldown == 0:  # Northeast
        player.try_move(1, -1, world)
    
    player.update()  # Update cooldowns

    # Draw player
    player_px, player_py = player.get_pixel_pos(origin)
    if (-50 <= player_px <= WIDTH + 50 and -50 <= player_py <= HEIGHT + 50):
        # Player body (Mars suit!)
        pygame.draw.circle(screen, (200, 200, 200), (player_px, player_py), 12)  # Suit
        pygame.draw.circle(screen, (100, 150, 255), (player_px, player_py), 8)   # Helmet
        pygame.draw.circle(screen, (255, 255, 255), (player_px-2, player_py-2), 2)  # Helmet reflection
        
        # Movement cooldown indicator
        if player.move_cooldown > 0:
            # Red circle shows movement delay
            cooldown_radius = int(15 * (player.move_cooldown / max(player.max_cooldown.values())))
            pygame.draw.circle(screen, (255, 50, 50, 100), (player_px, player_py), cooldown_radius, 2)

    draw_color_key(screen, FONT)
    draw_debug_info(screen, FONT, mouse_pos, center_hex_q, center_hex_r, origin, player)
    real_screen.blit(screen, (0, 0))
    pygame.display.flip()
    #deltarune = clock.tick(60)
    # vsync
    deltarune = clock.tick(60)
    # vsync
    
    fps = 1000 / deltarune if deltarune > 0 else 0
    fps = clock.get_fps()
    pygame.display.set_caption(f"debug: fps {fps:.1f} | hexes: {hexes_drawn}/{len(visible_tiles)}" if zxc < 5 else "this aint deltarune")

pygame.quit()
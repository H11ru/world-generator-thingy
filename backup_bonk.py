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
    random.seed(h)
    angle = random.random() * 2 * math.pi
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

        # Distance-based falloff
        distance = abs(q) + abs(r) + abs(-q-r)
        distance_factor = min(1.0, distance / 50.0)  # Gradual falloff
        if distance > 500:
            return EWALL
        # Combine noise values for terrain selection
        if distance < 2:
            return SPAWN
        
        # meteors, are unpredictable. duh. so they will be anywhere not close to spawn and ignore all noise maps
        if random.random() < 0.01 and distance > 5:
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
        
        
    def __getitem__(self, coords):
        """Get tile, generating it if it doesn't exist"""
        q, r = coords
        
        if coords not in self.grid:
            # Generate the tile on first access
            self.grid[coords] = self._generate_tile(q, r)
            #print(f"Generated {self.grid[coords]} at ({q}, {r})")
        
        return self.grid[coords]
    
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
world = ProceduralHexGrid(seed=6942)

# whip up a fast visualizer for this with a color key in te top left and moving with WASD
# Pygame setup
pygame.init()
WIDTH, HEIGHT = 900, 700
TILE_SIZE = 40
FONT = pygame.font.SysFont("consolas", 18)
real_screen = pygame.display.set_mode((WIDTH, HEIGHT))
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

def draw_debug_info(surface, font, mouse_pos, center_q, center_r, origin):
    """Show debug info for hex under mouse"""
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
            f"Type: {tile_type}"
        ]
        
        y_offset = HEIGHT - 120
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

# Camera state - now using floating point for smooth movement
camera_x, camera_y = 0.0, 0.0  # Pixel-based camera position
CAMERA_SPEED = 5

clock = pygame.time.Clock()
running = True

while running:
    # Event handling
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    # WASD movement - smooth pixel-based movement
    keys = pygame.key.get_pressed()
    if keys[pygame.K_w]:
        camera_y -= CAMERA_SPEED * (5 if keys[pygame.K_LSHIFT] else 1)
    if keys[pygame.K_s]:
        camera_y += CAMERA_SPEED * (5 if keys[pygame.K_LSHIFT] else 1)
    if keys[pygame.K_a]:
        camera_x -= CAMERA_SPEED * (5 if keys[pygame.K_LSHIFT] else 1)
    if keys[pygame.K_d]:
        camera_x += CAMERA_SPEED * (5 if keys[pygame.K_LSHIFT] else 1)

    screen.fill((20, 20, 30))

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
        px, py = hex_to_pixel(q, r, TILE_SIZE, origin)
        
        # Better culling - check if hex is actually visible with larger margin
        hex_size = TILE_SIZE * 1.2  # Account for hex shape extending beyond center
        if (-hex_size <= px <= WIDTH + hex_size and 
            -hex_size <= py <= HEIGHT + hex_size):
            
            draw_hex(screen, color, (px, py), TILE_SIZE, 0)
            hexes_drawn += 1
            
            if (q, r) == (hex_q, hex_r):
                pygame.draw.circle(screen, (255, 0, 0), (px, py), 5)

    draw_color_key(screen, FONT)
    draw_debug_info(screen, FONT, mouse_pos, center_hex_q, center_hex_r, origin)
    real_screen.blit(screen, (0, 0))
    pygame.display.flip()
    deltarune = clock.tick(60)
    fps = 1000 / deltarune if deltarune > 0 else 0
    pygame.display.set_caption(f"debug: fps {fps:.1f} | hexes: {hexes_drawn}/{len(visible_tiles)}")

pygame.quit()
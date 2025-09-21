# test program
import pygame

import screeninfo
print(screeninfo.get_monitors())
for m in screeninfo.get_monitors():
    print(m)
    print(m.width, m.height, m.x, m.y)


pygame.init()
screen = pygame.display.set_mode((400, 400), vsync=True)
pygame.display.set_caption("Test program flasher - DRAG TO EACH MONITOR")
clock = pygame.time.Clock()

d = 0
while True:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            exit()
    d += 1
    screen.fill((0, 0, 0) if d % 2 == 0 else (255, 255, 255))
    pygame.display.flip()
    clock.tick()
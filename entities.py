"""Implement the Skyfall objects here. See SPEC.md for the full contract."""

import math
import random

import pygame

import constants as config


def _draw_enemy_ship(surface, rect, color, outline):
    """Draw an enemy hull scaled to its rectangle."""
    x, y = rect.center
    shape = [(0, 0.46), (0.46, -0.09), (0.4, -0.4),
             (0, -0.18), (-0.4, -0.4), (-0.46, -0.09)]
    points = [(x + dx * rect.width, y + dy * rect.height) for dx, dy in shape]
    pygame.draw.polygon(surface, color, points)
    pygame.draw.polygon(surface, outline, points, 2)
    pygame.draw.rect(surface, config.BACKGROUND, (x - 4, y, 8, 4))


class VisualObject:
    """Share rectangle storage and collision checks across visible objects."""

    def __init__(self, rect: pygame.Rect):
        self.rect = rect

    def overlaps(self, other) -> bool:
        return self.rect.colliderect(other.rect)

    def draw(self, surface):
        """Draw this object on the supplied Pygame surface."""
        raise NotImplementedError("Implement draw() in the subclass.")


# TODO 1 — Choose the parent classes.
# The class declarations are valid Python as written. Add a base class
# where it makes sense. You can define extra shared classes above their
# first use. Ask what each object can inherit before writing its methods.


class HomeBase:
    def __init__(self, health, armor):
        # TODO — Store the supplied HP and armor. The HUD needs to read both.
        # Decide how to expose those values while keeping health changes
        # in take_hit() and repair(), and armor changes in upgrade_armor().
        raise NotImplementedError

    def take_hit(self, damage):
        if damage <= 0:
            return
        self._health = max(0, self._health - max(1, damage - self._armor))

    def repair(self):
        self._health = min(config.BASE_MAX_HEALTH, self._health + config.BASE_REPAIR_AMOUNT)

    def upgrade_armor(self):
        self._armor += 1

class Projectile(VisualObject):
    def __init__(self, rect, damage):
        super().__init__(rect)
        self.__damage = damage

    @property # damage getter
    def damage(self):
        return self.__damage

    def update(self, dt):
        raise NotImplementedError

class Laser(Projectile):
    def __init__(self, x, y, damage):
        # TODO — Make a narrow rectangle with midbottom at (x, y). Save
        # the damage for this shot and an unrounded vertical position.
        raise NotImplementedError

    def update(self, dt):
        # TODO — Move the laser upward by its speed times dt. Which
        self._y -= config.LASER_SPEED * dt
        self.rect.y = round(self._y)

    def draw(self, surface):
        pygame.draw.rect(surface, "#9dfdee", self.rect, border_radius=2)

class EnemyShot(Projectile):
    def __init__(self, origin, target, damage, targets_base=False):
        # TODO — Center the rectangle at origin. Save damage and the
        # targets_base flag. Use the vector from origin to target to
        # calculate a velocity. Normalize before multiplying by speed,
        # so distance to the target does not affect speed. If both points
        # coincide, aim down. Choose the speed based on targets_base.
        raise NotImplementedError

    def update(self, dt):
        # TODO — Advance the precise position by velocity * dt and update
        self._position += self._velocity * dt
        self.rect.center = (round(self._position.x), round(self._position.y))

    def draw(self, surface):
        color = "#ffbe68" if self.targets_base else "#ff6991"
        pygame.draw.ellipse(surface, color, self.rect)
        pygame.draw.ellipse(surface, "#fff0d8", self.rect.inflate(-4, -4))

class KillableEntity(VisualObject):
    def __init__(self, max_health, speed, x, y):
        self.__max_health = max_health
        self.__speed = speed
        self.__health = max_health
        self.__x = x
        self.__y = y

    @property
    def max_health(self):
        return self.__max_health

    @property
    def speed(self):
        return self.__speed

    @property
    def health(self):
        return self.__health

    def take_hit(self, damage):
        self.__health = max(0, self.__health - damage)


class Player(KillableEntity):
    def __init__(self, x, y, upgrades):
        # TODO — Create a rectangle with midbottom at (x, y). Use the
        # chosen parent's initializer if it owns rectangle storage.
        # Compute max_health, speed, damage, and fire_rate from constants
        # and the corresponding upgrade ranks. A missing key is rank 0.
        # Start with full health and no recovery time remaining. Decide
        # where to store precise positions and how the HUD reads health.
        raise NotImplementedError

    def move(self, direction, dt, arena):
        self._recovery = max(0.0, self._recovery - dt)
        dx, dy = direction
        if dx or dy:
            length = math.hypot(dx, dy)
            step = self.speed * dt / length
            self._x += dx * step
            self._y += dy * step
        self._x = min(max(self._x, arena.left), arena.right - self.rect.width)
        self._y = min(max(self._y, arena.top), arena.bottom - self.rect.height)
        self.rect.topleft = (round(self._x), round(self._y))

    def take_hit(self, damage=1):
        if self._recovery > 0:
            return
        super().take_hit(damage)
        self._recovery = config.PLAYER_HIT_COOLDOWN

    def draw(self, surface):
        x, y = self.rect.midtop
        half_width = self.rect.width // 2 - 1
        tail = self.rect.height - 2
        points = [(x, y), (x + half_width, y + tail),
                  (x, y + tail - 7), (x - half_width, y + tail)]
        pygame.draw.polygon(surface, "#55e0df", points)
        pygame.draw.polygon(surface, "#b7fffa", points, 2)
        pygame.draw.circle(surface, "#17556d", self.rect.center, 5)

class EnemyShip(KillableEntity):
    def __init__(self, x, speed, wave=1):
        rect = pygame.Rect(0, 0, self.SIZE, self.SIZE)
        rect.midbottom = (x, 0)
        super().__init__(rect)
        self._speed = speed
        self._y = float(rect.y)
        self._max_health = self.HIT_POINTS + self.HEALTH_GROWTH * (wave - 1)
        self._health = self._max_health

    def take_hit(self, damage):
        super().take_hit(damage)
        return self._health == 0

    def update(self, dt, arena):
        # TODO — Move down using the supplied speed and dt. Preserve
        # fractional movement and keep the drawing rectangle in sync.
        raise NotImplementedError

class LightEnemy(EnemyShip):
    SIZE=config.LIGHT_SIZE
    HIT_POINTS=config.LIGHT_HIT_POINTS
    HEALTH_GROWTH=config.LIGHT_HEALTH_GROWTH

    # TODO — Supply the light ship's required class attributes (SIZE,
    # BASE_SPEED, XP_REWARD, UPGRADE_REWARD, BASE_DAMAGE) from constants.py.
    # The shared methods below are candidates for a parent you design.
    # Move them there if other enemies should inherit the same behavior.

    def draw(self, surface):
        _draw_enemy_ship(surface, self.rect, config.LIGHT_COLOR, config.LIGHT_OUTLINE)

class MediumEnemy(EnemyShip):
    SIZE=config.MEDIUM_SIZE
    HIT_POINTS=config.MEDIUM_HIT_POINTS
    HEALTH_GROWTH=config.MEDIUM_HEALTH_GROWTH

    # TODO — Supply the medium ship's class attributes. Reuse the setup
    # for HP and bounds from whichever parent you choose.

    def __init__(self, x, speed, wave=1):
        # TODO — Set up the shared enemy state through your parent.
        # Then choose an initial direction (-1 left or +1 right) and
        # store a precise horizontal position.
        super().__init__(x, speed, wave)
        self.__direction = random.choice((-1, 1))

    def update(self, dt, arena):
        super().update(dt, arena)
        turn_chance = 1 - (1 - config.MEDIUM_TURN_CHANCE_PER_FRAME) ** (
            dt * config.TURN_REFERENCE_FPS)
        if random.random() < turn_chance:
            self._direction = -self._direction
        self._x += self._direction * self._speed * config.MEDIUM_SIDEWAYS_SPEED_RATIO * dt
        if self._x <= arena.left:
            self._x = arena.left
            self._direction = 1
        elif self._x >= arena.right - self.rect.width:
            self._x = arena.right - self.rect.width
            self._direction = -1
        self.rect.x = round(self._x)

    def draw(self, surface):
        _draw_enemy_ship(surface, self.rect, config.MEDIUM_COLOR, config.MEDIUM_OUTLINE)

class HeavyEnemy(EnemyShip):
    # TODO — Give the heavy ship its own constants and choose a parent
    # that provides its straight descent and health behavior.
    # See if the provided drawing method is the only override it needs.

    def draw(self, surface):
        _draw_enemy_ship(surface, self.rect, config.HEAVY_COLOR, config.HEAVY_OUTLINE)

class Boss(EnemyShip):
    def __init__(self, x, speed, wave=1):
        super().__init__(x, speed, wave)
        self._x = float(self.rect.x)
        self._direction = random.choice((-1, 1))
        self._fire_timer = config.BOSS_FIRST_VOLLEY_DELAY

    def update(self, dt, arena):
        patrol_top = arena.top + config.BOSS_PATROL_TOP_OFFSET
        if self._y < patrol_top:
            self._y = min(patrol_top, self._y + self._speed * dt)
            self.rect.y = round(self._y)
            return
        left = arena.left + config.BOSS_PATROL_SIDE_MARGIN
        right = arena.right - config.BOSS_PATROL_SIDE_MARGIN - self.rect.width
        self._x += self._direction * self._speed * dt
        if self._x <= left:
            self._x = left
            self._direction = 1
        elif self._x >= right:
            self._x = right
            self._direction = -1
        self.rect.x = round(self._x)
        self._fire_timer -= dt

class MinorBoss(Boss):
    # TODO — Supply the minor boss settings, including PLAYER_DAMAGE.
    # The final boss patrols too. Decide where the shared boss state
    # and behavior belong before implementing these methods.

    def fire(self, player, wave):
        # TODO — Return [] if the next volley is not due. Otherwise
        # reset the timer and return EnemyShot objects. Use the boss's
        # bottom center for the origin. Aim one at player.rect.center
        # and one down at the base, marked targets_base=True. The base
        # torpedo deals damage equal to the wave number.
        raise NotImplementedError

    def draw(self, surface):
        _draw_enemy_ship(surface, self.rect, config.MINOR_BOSS_COLOR, config.MINOR_BOSS_OUTLINE)

class FinalBoss(Boss):
    # TODO — Supply the final boss settings. Reuse the patrol behavior
    # and use the firing interval and spread angles for this boss.

    def fire(self, player, wave):
        if self._fire_timer > 0:
            return []
        self._fire_timer = config.FINAL_BOSS_VOLLEY_INTERVAL
        origin = pygame.Vector2(self.rect.midbottom)
        aim = pygame.Vector2(player.rect.center) - origin
        if aim.length_squared() == 0:
            aim = pygame.Vector2(0, 1)
        return [EnemyShot(origin, origin + aim.rotate(angle), config.FINAL_BOSS_PLAYER_DAMAGE)
                for angle in config.FINAL_BOSS_AIM_OFFSETS]

    def draw(self, surface):
        _draw_enemy_ship(surface, self.rect, config.FINAL_BOSS_COLOR, config.FINAL_BOSS_OUTLINE)

class Explosion(VisualObject):
    def __init__(self, center, size):
        # TODO — Store a square rectangle centered on center and set
        # self._age to zero. The provided draw method uses self._age and
        # the rectangle's width to determine the burst size.
        raise NotImplementedError

    def update(self, dt):
        self._age += dt
        return self._age < config.EXPLOSION_DURATION

    def draw(self, surface):
        progress = min(1, self._age / config.EXPLOSION_DURATION)
        radius = self.rect.width * (0.18 + progress)
        center = self.rect.center
        if progress < 0.35:
            pygame.draw.circle(surface, "#fff3b0", center, round(radius * 0.65))
        color = "#ffce69" if progress < 0.5 else "#e46a4e"
        pygame.draw.circle(surface, color, center, round(radius), 2)
        x, y = center
        for index in range(8):
            angle = index * math.tau / 8
            spark = (round(x + math.cos(angle) * radius),
                     round(y + math.sin(angle) * radius))
            pygame.draw.circle(surface, color, spark, max(1, round(4 * (1 - progress))))

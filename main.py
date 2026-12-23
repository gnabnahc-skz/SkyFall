"""Provided Skyfall game code. Implement the game objects in entities.py."""

import json
from pathlib import Path
import random
from tempfile import NamedTemporaryFile

import pygame

import constants as config
from constants import (
    BACKGROUND, DIFFICULTY_SPEED, HEIGHT, MENU_STATES, MUTED, PURCHASES,
    SAVE_PATH, SCREEN, TEXT, UPGRADE_COST, UPGRADES, WAVES, WIDTH,
)
from entities import (
    EnemyShot, Explosion, FinalBoss, HeavyEnemy, HomeBase, Laser, LightEnemy,
    MediumEnemy, MinorBoss, Player,
)


class Game:
    def __init__(self, surface, save_path=SAVE_PATH):
        self.surface = surface
        self.save_path = save_path
        self.font = pygame.font.Font(None, 28)
        self.button_font = pygame.font.Font(None, 24)
        self.title_font = pygame.font.Font(None, 72)
        self.arena = pygame.Rect(32, 52, WIDTH - 64, HEIGHT - 60)
        self.best_score = 0
        self.checkpoint = self.load_checkpoint()
        self.reset()
        self.state = "ready"

    def load_checkpoint(self):
        try:
            data = json.loads(self.save_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict):
            return None
        level, score = data.get("level"), data.get("score")
        base_health = data.get("base_health")
        if "base_health" not in data:
            escaped = data.get("escaped", 0)
            if type(escaped) is not int or not 0 <= escaped < 5:
                return None
            base_health = config.BASE_MAX_HEALTH - 3 * escaped
        upgrades = data.get("upgrades", {})
        pending = data.get("pending", False)
        upgrade_points = data.get("upgrade_points", UPGRADE_COST if pending is True else 0)
        difficulty = data.get("difficulty", "Medium")
        if not (
            type(level) is int and level >= 2
            and type(score) is int and score >= 0
            and type(base_health) is int and 0 < base_health <= config.BASE_MAX_HEALTH
            and type(pending) is bool
            and type(upgrade_points) is int and upgrade_points >= 0
            and isinstance(difficulty, str) and difficulty in DIFFICULTY_SPEED
            and isinstance(upgrades, dict)
            and all(key in UPGRADES and type(value) is int and value >= 0
                    for key, value in upgrades.items())
        ):
            return None
        return dict(
            level=min(level, len(WAVES)), score=score, base_health=base_health,
            upgrades=upgrades, pending=pending, difficulty=difficulty,
            upgrade_points=upgrade_points,
        )

    def save_checkpoint(self):
        data = dict(
            level=self.level, score=self.score, base_health=self.base.health,
            upgrades=self.upgrades.copy(), pending=self.state == "checkpoint",
            difficulty=self.difficulty,
            upgrade_points=self.upgrade_points,
        )
        temporary_path = None
        try:
            with NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.save_path.parent, delete=False
            ) as save_file:
                temporary_path = Path(save_file.name)
                json.dump(data, save_file)
            temporary_path.replace(self.save_path)
        except OSError:
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    pass
            return "Checkpoint could not be saved"
        self.checkpoint = data
        return "Checkpoint saved"

    def reset(
        self, level=1, score=0, base_health=config.BASE_MAX_HEALTH, upgrades=None,
        pending=False, difficulty="Medium", upgrade_points=0,
    ):
        self.score = score
        self.difficulty = difficulty
        self.upgrades = dict(upgrades or {})
        self.base = HomeBase(base_health, self.upgrades.get("armor", 0))
        self.upgrade_points = upgrade_points
        self.best_score = max(self.best_score, score)
        self.start_level(level)
        self.state = "checkpoint" if pending else "playing"
        if pending:
            self.notice = "Checkpoint loaded"

    def start_level(self, level):
        self.level = level
        self.player = Player(WIDTH // 2, HEIGHT - 33, self.upgrades)
        self.hazards = []
        self.lasers = []
        self.enemy_shots = []
        self.explosions = []
        light, medium, heavy, boss = WAVES[level - 1]
        self.wave_queue = [LightEnemy] * light + [MediumEnemy] * medium + [HeavyEnemy] * heavy
        random.shuffle(self.wave_queue)
        if boss is not None:
            boss_type = {"minor": MinorBoss, "final": FinalBoss}[boss]
            self.wave_queue.insert(0, boss_type)
        self.until_spawn = config.FIRST_SPAWN_DELAY
        self.shot_cooldown = 0.0
        self.notice = ""

    def select_upgrade(self, upgrade):
        if self.state != "checkpoint":
            return
        if upgrade == "launch":
            self.state = "playing"
            self.notice = self.save_checkpoint()
            return
        if upgrade not in PURCHASES or not self.can_purchase(upgrade):
            return
        self.upgrade_points -= UPGRADE_COST
        if upgrade == "repair":
            self.base.repair()
        else:
            self.upgrades[upgrade] = self.upgrades.get(upgrade, 0) + 1
            if upgrade == "armor":
                self.base.upgrade_armor()
            else:
                self.player = Player(WIDTH // 2, HEIGHT - 33, self.upgrades)
        self.notice = self.save_checkpoint()

    def can_purchase(self, upgrade):
        return self.upgrade_points >= UPGRADE_COST and (
            upgrade != "repair" or self.base.health < config.BASE_MAX_HEALTH
        )

    def spawn_hazard(self):
        if not self.wave_queue:
            return
        hazard_type = self.wave_queue[-1]
        is_boss = hazard_type in (MinorBoss, FinalBoss)
        if is_boss and self.hazards:
            return
        self.wave_queue.pop()
        margin = hazard_type.SIZE // 2
        x = self.arena.centerx if is_boss else random.randint(
            self.arena.left + margin, self.arena.right - margin
        )
        starting_speed = hazard_type.BASE_SPEED * DIFFICULTY_SPEED[self.difficulty]
        speed = starting_speed + config.WAVE_SPEED_BONUS * (self.level - 1) / (self.level + config.WAVE_SPEED_OFFSET)
        self.hazards.append(hazard_type(x, speed, self.level))

    def update(self, dt, direction, firing=False):
        self.explosions = [effect for effect in self.explosions if effect.update(dt)]
        if self.state == "defeated" and not self.explosions:
            self.state = "game_over"
        if self.state == "won" and not self.explosions:
            self.state = "victory"
        if self.state != "playing":
            return
        self.player.move(direction, dt, self.arena)

        self.shot_cooldown = max(0.0, self.shot_cooldown) - dt
        if firing and self.shot_cooldown <= 0:
            self.lasers.append(Laser(*self.player.rect.midtop, self.player.damage))
            self.shot_cooldown += 1 / self.player.fire_rate

        self.until_spawn -= dt
        if self.until_spawn <= 0:
            self.spawn_hazard()
            spawn_scale = 1 + config.SPAWN_SCALE_PER_WAVE * (self.level - 1)
            self.until_spawn += config.MIN_SPAWN_INTERVAL + config.SPAWN_INTERVAL_RANGE / spawn_scale

        for hazard in self.hazards:
            hazard.update(dt, self.arena)

        self.update_lasers(dt)
        self.resolve_enemies()
        self.update_enemy_shots(dt)

        self.best_score = max(self.best_score, self.score)
        if self.player.health == 0 or self.base.health == 0:
            if self.player.health == 0:
                self.explosions.append(Explosion(self.player.rect.center, self.player.rect.width))
            self.state = "defeated"
        elif not self.wave_queue and not self.hazards:
            self.enemy_shots.clear()
            if self.level == len(WAVES):
                self.state = "won"
            else:
                effects = self.explosions
                self.start_level(self.level + 1)
                self.explosions = effects
                self.state = "checkpoint"
                self.notice = self.save_checkpoint()

    def update_lasers(self, dt):
        active_lasers = []
        for laser in self.lasers:
            laser.update(dt)
            target = next((hazard for hazard in self.hazards if laser.overlaps(hazard)), None)
            if target is not None:
                if target.take_hit(laser.damage):
                    self.hazards.remove(target)
                    self.score += target.XP_REWARD
                    self.upgrade_points += target.UPGRADE_REWARD
                    self.explosions.append(Explosion(target.rect.center, target.SIZE))
            elif laser.rect.bottom > 0:
                torpedo = next(
                    (shot for shot in self.enemy_shots if shot.targets_base and laser.overlaps(shot)),
                    None,
                )
                if torpedo is None:
                    active_lasers.append(laser)
                else:
                    self.enemy_shots.remove(torpedo)
                    self.explosions.append(Explosion(torpedo.rect.center, 10))
        self.lasers = active_lasers

    def resolve_enemies(self):
        remaining = []
        for hazard in self.hazards:
            if isinstance(hazard, (MinorBoss, FinalBoss)):
                self.enemy_shots.extend(hazard.fire(self.player, self.level))
                if hazard.overlaps(self.player):
                    self.player.take_hit(hazard.PLAYER_DAMAGE)
                remaining.append(hazard)
            elif hazard.overlaps(self.player):
                self.player.take_hit()
                self.explosions.append(Explosion(hazard.rect.center, hazard.SIZE))
            elif hazard.rect.top < HEIGHT:
                remaining.append(hazard)
            else:
                self.base.take_hit(hazard.BASE_DAMAGE + self.level - 1)
                impact = hazard.rect.centerx, HEIGHT - 8
                self.explosions.append(Explosion(impact, hazard.SIZE))
        self.hazards = remaining

    def update_enemy_shots(self, dt):
        remaining = []
        for shot in self.enemy_shots:
            shot.update(dt)
            if shot.overlaps(self.player):
                self.player.take_hit(shot.damage)
                self.explosions.append(Explosion(shot.rect.center, 10))
            elif shot.targets_base and shot.rect.bottom >= self.arena.bottom:
                self.base.take_hit(shot.damage)
                self.explosions.append(Explosion((shot.rect.centerx, self.arena.bottom), 17))
            elif SCREEN.colliderect(shot.rect):
                remaining.append(shot)
        self.enemy_shots = remaining

    def draw(self):
        self.surface.fill(BACKGROUND)
        for y in range(36, HEIGHT, 36):
            offset = y % 72 // 2
            for x in range(52 + offset, WIDTH - 40, 36):
                pygame.draw.circle(self.surface, "#25334a", (x, y), 1)

        left_border = pygame.Rect(0, 0, self.arena.left, HEIGHT)
        right_border = pygame.Rect(self.arena.right, 0, WIDTH - self.arena.right, HEIGHT)
        pygame.draw.rect(self.surface, "#263751", left_border)
        pygame.draw.rect(self.surface, "#263751", right_border)
        base_line = pygame.Rect(self.arena.left, self.arena.bottom, self.arena.width, 8)
        pygame.draw.rect(self.surface, "#34435a", base_line)
        base_line.width = round(base_line.width * self.base.health / config.BASE_MAX_HEALTH)
        base_color = "#ff875e" if self.base.health <= 5 else "#55e0df"
        pygame.draw.rect(self.surface, base_color, base_line)
        for hazard in self.hazards:
            hazard.draw(self.surface)
        for laser in self.lasers:
            laser.draw(self.surface)
        for shot in self.enemy_shots:
            shot.draw(self.surface)
        if self.player.health > 0:
            self.player.draw(self.surface)
        for explosion in self.explosions:
            explosion.draw(self.surface)

        pygame.draw.rect(self.surface, BACKGROUND, (32, 0, WIDTH - 64, 52))
        self.surface.blit(self.font.render(f"XP  {self.score:04d}", True, TEXT), (49, 8))
        points = self.font.render(f"UPGRADE PTS  {self.upgrade_points}", True, MUTED)
        self.surface.blit(points, (49, 28))
        wave = self.font.render(f"WAVE {self.level}/{len(WAVES)}", True, TEXT)
        self.surface.blit(wave, wave.get_rect(midtop=(WIDTH // 2, 8)))
        remaining = len(self.wave_queue) + len(self.hazards)
        enemy_count = self.font.render(f"ENEMIES LEFT {remaining}", True, MUTED)
        self.surface.blit(enemy_count, enemy_count.get_rect(midtop=(WIDTH // 2, 28)))
        health = self.font.render(f"HP {self.player.health}/{self.player.max_health}", True, "#55e0df")
        self.surface.blit(health, health.get_rect(topright=(672, 8)))
        base_status = f"BASE {self.base.health}/{config.BASE_MAX_HEALTH}  ·  ARMOR {self.base.armor}"
        base_health = self.font.render(base_status, True, base_color)
        self.surface.blit(base_health, base_health.get_rect(topright=(672, 28)))

        if self.state == "ready":
            self.draw_panel(
                "Skyfall", "Arrow keys or WASD to move · Space to fire",
                self.start_prompt(),
            )
        elif self.state == "game_over":
            reason = "Home base destroyed" if self.base.health == 0 else "Ship destroyed"
            self.draw_panel(
                "Game over", f"{reason}   ·   XP {self.score:04d}   ·   Best {self.best_score:04d}",
                self.start_prompt(),
            )
        elif self.state == "victory":
            self.draw_panel(
                "Base defended", f"Final boss destroyed   ·   XP {self.score:04d}",
                self.start_prompt(),
            )
        elif self.state == "checkpoint":
            self.draw_panel(
                f"Wave {self.level}",
                f"{self.upgrade_points} upgrade points   ·   {UPGRADE_COST} per upgrade", "",
                footer=self.notice,
            )
        elif self.state == "playing" and self.notice == "Checkpoint could not be saved":
            self.surface.blit(self.font.render(self.notice, True, "#ff875e"), (48, HEIGHT - 30))

        for value, label, rect in self.choice_buttons():
            selected = value == self.difficulty
            affordable = value not in PURCHASES or self.can_purchase(value)
            fill = "#22565e" if selected else "#233650"
            border = "#55e0df" if selected else "#486584"
            if not affordable:
                fill, border = "#192539", "#34435a"
            pygame.draw.rect(self.surface, fill, rect, border_radius=6)
            pygame.draw.rect(self.surface, border, rect, 2, border_radius=6)
            image = self.button_font.render(label, True, TEXT if affordable else MUTED)
            self.surface.blit(image, image.get_rect(center=rect.center))

    def choice_buttons(self):
        if self.state == "checkpoint":
            labels = zip(
                PURCHASES, (f"1  Speed +{config.SPEED_UPGRADE_STEP}", "2  Max HP +1", "3  Damage +1", "4  Fire rate +1",
                            "5  Base armor +1", f"6  Repair base +{config.BASE_REPAIR_AMOUNT}"),
            )
            buttons = [
                (value, label, pygame.Rect(114 + 166 * (index % 3), 257 + 38 * (index // 3), 160, 34))
                for index, (value, label) in enumerate(labels)
            ]
            buttons.append(("launch", "Launch next wave", pygame.Rect(WIDTH // 2 - 105, 337, 210, 30)))
            return buttons
        elif self.state in MENU_STATES:
            labels = ((difficulty, difficulty) for difficulty in DIFFICULTY_SPEED)
            top = HEIGHT // 2 + 63
        else:
            return []
        return [
            (value, label, pygame.Rect(WIDTH // 2 - 231 + 156 * index, top, 150, 36))
            for index, (value, label) in enumerate(labels)
        ]

    def click(self, position):
        for value, _, rect in self.choice_buttons():
            if rect.collidepoint(position):
                if self.state == "checkpoint":
                    self.select_upgrade(value)
                else:
                    self.difficulty = value
                return

    def start_prompt(self):
        if self.checkpoint is not None:
            return f"Enter: new game   ·   C: resume wave {self.checkpoint['level']}"
        return "Press Enter for a new game"

    def change_difficulty(self, direction):
        options = tuple(DIFFICULTY_SPEED)
        index = options.index(self.difficulty)
        self.difficulty = options[(index + direction) % len(options)]

    def draw_panel(self, title, detail, action, footer=""):
        panel = pygame.Rect(0, 0, 552, 280 if self.state == "checkpoint" else 230)
        panel.center = SCREEN.center
        pygame.draw.rect(self.surface, "#192539", panel, border_radius=16)
        pygame.draw.rect(self.surface, "#486584", panel, 2, border_radius=16)
        for label, font, color, offset in (
            (title, self.title_font, TEXT, 58),
            (detail, self.font, MUTED, 108 if self.state == "checkpoint" else 116),
            (action, self.font, "#55e0df", 161),
            (footer, self.font, MUTED, panel.height - 19),
        ):
            image = font.render(label, True, color)
            self.surface.blit(image, image.get_rect(center=(panel.centerx, panel.top + offset)))


def main():
    pygame.init()
    try:
        surface = pygame.display.set_mode(SCREEN.size)
        pygame.display.set_caption("Skyfall")
        clock = pygame.time.Clock()
        game = Game(surface)
        number_keys = (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6)
        upgrade_keys = dict(zip(number_keys, PURCHASES))
        upgrade_keys[pygame.K_RETURN] = "launch"

        while True:
            dt = min(clock.tick(config.TARGET_FPS) / 1000, config.MAX_TIME_STEP)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    game.click(event.pos)
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        return
                    if game.state == "checkpoint" and event.key in upgrade_keys:
                        game.select_upgrade(upgrade_keys[event.key])
                    elif event.key == pygame.K_RETURN and game.state in MENU_STATES:
                        game.reset(difficulty=game.difficulty)
                    elif event.key in (pygame.K_LEFT, pygame.K_RIGHT) and game.state in MENU_STATES:
                        game.change_difficulty(-1 if event.key == pygame.K_LEFT else 1)
                    elif event.key == pygame.K_c and game.state in MENU_STATES:
                        if game.checkpoint is not None:
                            game.reset(**game.checkpoint)

            keys = pygame.key.get_pressed()
            left = keys[pygame.K_LEFT] or keys[pygame.K_a]
            right = keys[pygame.K_RIGHT] or keys[pygame.K_d]
            up = keys[pygame.K_UP] or keys[pygame.K_w]
            down = keys[pygame.K_DOWN] or keys[pygame.K_s]
            direction = (int(right) - int(left), int(down) - int(up))
            game.update(dt, direction, keys[pygame.K_SPACE])
            game.draw()
            pygame.display.flip()
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()

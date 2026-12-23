"""Behavior checks for the student classes, independent of the game loop."""

import unittest

import pygame

import entities


ARENA = pygame.Rect(32, 52, 656, 480)


class EntityTests(unittest.TestCase):
    def test_laser_and_enemy_overlap_and_edge_contact(self):
        enemy = entities.LightEnemy(350, 100)
        enemy.update(2, ARENA)
        x, bottom = enemy.rect.midbottom
        overlapping = entities.Laser(x, bottom + 1, 2)
        touching = entities.Laser(x, bottom, 2)
        touching.rect.top = bottom
        self.assertTrue(enemy.overlaps(overlapping))
        self.assertTrue(overlapping.overlaps(enemy))
        self.assertFalse(enemy.overlaps(touching))
        self.assertFalse(touching.overlaps(enemy))

    def test_base_armor_upgrade_and_repair(self):
        base = entities.HomeBase(16, 1)
        base.upgrade_armor()
        self.assertEqual(base.armor, 2)
        base.take_hit(1)
        self.assertEqual(base.health, 15)
        base.take_hit(8)
        self.assertEqual(base.health, 9)
        base.repair()
        self.assertEqual(base.health, 15)
        base.repair()
        self.assertEqual(base.health, 16)
        base.take_hit(100)
        self.assertEqual(base.health, 0)

    def test_player_moves_at_its_speed_and_respects_bounds(self):
        player = entities.Player(350, 350, {})
        previous = player.rect.x
        player.move((1, 0), 0.1, ARENA)
        self.assertEqual(player.rect.x - previous, 36)
        player.move((-1, -1), 5, ARENA)
        self.assertEqual(player.rect.topleft, ARENA.topleft)
        player.move((1, 1), 5, ARENA)
        self.assertEqual(player.rect.bottomright, ARENA.bottomright)

    def test_player_upgrade_stats_and_damage_recovery(self):
        player = entities.Player(350, 350, {"speed": 1, "health": 2, "damage": 3, "fire_rate": 4})
        self.assertEqual((player.speed, player.health, player.max_health), (395, 7, 7))
        self.assertEqual((player.damage, player.fire_rate), (5, 11))
        player.take_hit(2)
        player.take_hit(2)
        self.assertEqual(player.health, 5)
        player.move((0, 0), 0.6, ARENA)
        player.take_hit(20)
        self.assertEqual(player.health, 0)

    def test_laser_flies_up_and_retains_its_damage(self):
        laser = entities.Laser(350, 300, 2)
        start = laser.rect.copy()
        laser.update(0.1)
        self.assertEqual((laser.rect.x, laser.rect.y), (start.x, start.y - 56))
        self.assertEqual(laser.damage, 2)

    def test_enemy_shot_moves_in_the_original_aim_direction(self):
        shot = entities.EnemyShot((300, 100), (400, 100), 2)
        shot.update(0.1)
        self.assertEqual(shot.rect.center, (328, 100))
        self.assertEqual(shot.damage, 2)
        self.assertFalse(shot.targets_base)

    def test_enemy_health_grows_by_class(self):
        for name, initial, growth in (
            ("LightEnemy", 1, 1), ("MediumEnemy", 3, 2), ("HeavyEnemy", 8, 3),
            ("MinorBoss", 20, 4), ("FinalBoss", 500, 0),
        ):
            for wave in (2, 6):
                with self.subTest(enemy=name, wave=wave):
                    enemy = getattr(entities, name)(300, 100, wave)
                    self.assertEqual(enemy.max_health, initial + growth * (wave - 1))
                    self.assertFalse(enemy.take_hit(enemy.max_health - 1))
                    self.assertTrue(enemy.take_hit(2))

    def test_enemies_descend_through_a_common_interface(self):
        for name in ("LightEnemy", "MediumEnemy", "HeavyEnemy"):
            with self.subTest(enemy=name):
                enemy = getattr(entities, name)(350, 100)
                start = enemy.rect.copy()
                enemy.update(0.1, ARENA)
                self.assertEqual(enemy.rect.y - start.y, 10)
                if name == "MediumEnemy":
                    self.assertNotEqual(enemy.rect.x, start.x)
                else:
                    self.assertEqual(enemy.rect.x, start.x)

    def test_bosses_fire_different_patterns(self):
        player = entities.Player(350, 450, {})
        for name, wave, aimed, torpedoes in (("MinorBoss", 3, 1, 1), ("FinalBoss", 6, 3, 0)):
            with self.subTest(boss=name):
                boss = getattr(entities, name)(350, 150, wave)
                for _ in range(300):
                    boss.update(1 / 60, ARENA)
                    volley = boss.fire(player, wave)
                    if volley:
                        break
                else:
                    self.fail("The boss did not fire after entering the arena.")
                self.assertEqual(sum(shot.targets_base for shot in volley), torpedoes)
                self.assertEqual(sum(not shot.targets_base for shot in volley), aimed)

    def test_explosion_expires(self):
        explosion = entities.Explosion((350, 100), 30)
        self.assertTrue(explosion.update(0.1))
        self.assertFalse(explosion.update(0.5))

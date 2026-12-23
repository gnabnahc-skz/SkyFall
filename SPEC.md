# Skyfall — Class specification

Implement the classes below in `entities.py`. The Pygame loop, controls,
waves, shop, and checkpoints are provided in `main.py`. Use the tuning
values in `constants.py`. Start with TODO 1 in `entities.py` by choosing the
parent classes. Then use the method TODOs as a guide. You can move a method
stub into a shared class when multiple objects need the same implementation.

Decide where inheritance can share behavior. The method names and readable
attributes below are what the provided game code and tests expect. You choose
how to group related classes, which values need internal storage, and which public
values should be read-only. For example, the HUD needs to read player HP.
Consider who should be allowed to change it and which method should enforce
the recovery period.

## Arguments used throughout

- **`dt`**. **Delta time**, the number of **seconds since the previous
  update**. At 60 frames per second it is about `0.0167`. Multiply a speed in
  pixels per second by `dt` to get the distance for this update. For example,
  `100 * 0.02` is 2 pixels. The provided loop gets milliseconds from
  `clock.tick()`, converts them to seconds, caps unusually long steps, and
  calls `game.update(dt, ...)`. The game passes that same `dt` to the
  objects it moves or updates. Your methods receive it as an argument,
  so they can also be called directly with a known value in a unit test.
- **`x`, `y`**. Screen coordinates in pixels. Positive x goes right and
  positive y goes down. A point such as `center` is an `(x, y)` pair.
- **`arena`**. A `pygame.Rect` describing the playable area, inside the fixed
  borders.
- **`direction`**. A pair `(dx, dy)`. Each component is −1, 0, or 1. For
  example, `(0, -1)` means up and `(0, 0)` means no movement.
- **`damage`**. A positive integer number of HP dealt by a shot or impact.
- **`wave`**. The current wave number, from 1 to 6.
- **`surface`**. The `pygame.Surface` to draw onto.
- **`other`**. Another object with a `pygame.Rect` named `rect`.

## Provided base class

`VisualObject` is already implemented in `entities.py`. Use it as a base
for the player, enemy ships, both kinds of shot, and explosions. They can
inherit from it directly or through another class you design.

- **`VisualObject(rect)`** stores the supplied `pygame.Rect` as `self.rect`.
  Create a rectangle with positive width and height and pass it to the
  parent constructor. When the object moves, keep the rectangle in sync
  with its position.
- **`overlaps(other)`** returns `True` if the two rectangles share area.
  Touching edges alone returns `False`.
- **`draw(surface)`** is supplied for every visible object. The base
  method raises `NotImplementedError` if called without an override.
  The ship methods use `pygame.draw.polygon()` for the hulls and outlines.

## HomeBase

- `HomeBase(health, armor)` creates the base with the supplied HP (0–16)
  and armor (a nonnegative integer). The game reads `health` and `armor`.
- `take_hit(damage)` subtracts armor from incoming damage, with a minimum
  of 1 damage per hit. Keep HP at or above zero.
- `repair()` restores 6 HP, up to a maximum of 16.
- `upgrade_armor()` adds 1 armor. All three state-changing methods return `None`.

## Player

- `Player(x, y, upgrades)` places the player's bottom center at `(x, y)`.
  `upgrades` is a dictionary of nonnegative integer ranks. A missing key
  means rank 0. The game can read the following stats.

  - **`max_health`** (upgrade key `health`). Starts at 5 HP and gains 1 HP per
    rank.
  - **`speed`**. Starts at 360 px/s and gains 35 px/s per rank.
  - **`damage`**. Starts at 2 HP per shot and gains 1 HP per shot per rank.
  - **`fire_rate`**. Starts at 7 shots/s and gains 1 shot/s per rank.

- `move(direction, dt, arena)` advances the player and the hit recovery
  timer. Keep the whole rectangle inside `arena`. Diagonal input should
  move at the same overall speed as input along one axis.
- `take_hit(damage=1)` subtracts damage and starts a 0.55-second recovery
  period. Ignore hits during recovery. Both methods return `None`.
- Readable `health` starts at `max_health` and stays between zero and that
  maximum. Track position precisely enough to preserve fractional movement.

## Laser and EnemyShot

- **`Laser(x, y, damage)`**
  - Starts with its bottom center at `(x, y)`.
  - `update(dt)` moves it straight up at 560 px/s and returns `None`.
- **`EnemyShot(origin, target, damage, targets_base=False)`**
  - `origin` sets the starting center. `target` sets the initial aim. Both are
    screen points. `targets_base` is a boolean.
  - `update(dt)` moves along the original aim at 210 px/s for a base torpedo
    or 280 px/s for an aimed shot, then returns `None`. Aim down if the points
    coincide.

Both expose fixed `damage` for that shot. `EnemyShot` also exposes
`targets_base`. Track precise position and, for an enemy shot, its direction
or velocity.

## Enemy ships

Every enemy ship has the following constructor and methods.

- `ClassName(x, speed, wave=1)` starts with its bottom center at `(x, 0)`.
  `speed` is the positive movement speed already calculated by the game,
  in pixels per second. Readable `max_health` is starting HP plus HP growth
  times `wave - 1`. Current HP starts full and stays between zero and
  `max_health`.
- `update(dt, arena)` moves the ship and advances any attack timers.
  Return `None`.
- `take_hit(damage)` subtracts damage, stopping at zero HP. Return
  `True` if the ship is now destroyed and `False` otherwise.

- **`LightEnemy`**
  - 1 starting HP. Gains 1 HP per wave after wave 1.
  - Straight down.
- **`MediumEnemy`**
  - 3 starting HP. Gains 2 HP per wave after wave 1.
  - Down and sideways. Reverse at the sides of the arena or by chance during
    an update. At 60 FPS, the turn chance is 2.5% per frame. Scale it to other
    frame lengths with `1 - (1 - 0.025) ** (dt * 60)`.
- **`HeavyEnemy`**
  - 8 starting HP. Gains 3 HP per wave after wave 1.
  - Straight down.
- **`MinorBoss`**
  - 20 starting HP. Gains 4 HP per wave after wave 1.
  - Descend into view, then patrol left and right near the top.
- **`FinalBoss`**
  - 500 HP.
  - Same patrol behavior as the minor boss.

Provide `SIZE` (pixels), `BASE_SPEED` (px/s), `XP_REWARD`, and
`UPGRADE_REWARD` as class attributes using the provided constants. Regular
enemies also expose `BASE_DAMAGE` for hitting the base. Bosses expose
`PLAYER_DAMAGE` for hitting the player. Medium ships and bosses need to
track horizontal direction. Decide where that state should live.

### Boss method

`fire(player, wave)` returns a list of `EnemyShot` objects due this update,
or an empty list. `player` is the current `Player` object. Use its
`rect.center` to aim. Start counting toward the first volley once the boss
enters its patrol area. Track the time remaining between volleys.

- `MinorBoss` fires every 2 seconds. Return one shot aimed at the player
  and one torpedo aimed down at the base. The torpedo's damage is `wave`.
- `FinalBoss` fires every 1.2 seconds. Return three player shots at −15°,
  0°, and +15° relative to the direction toward the player.

## Explosion

- `Explosion(center, size)` starts a burst around the supplied screen point.
  `size` is a positive burst scale in pixels. Give the object a square
  rectangle of that size centered at `center`. Set `self._age` to zero
  seconds so the provided drawing method can read it.
- `update(dt)` adds `dt` to `self._age`. Return `True` while age is less than
  0.42 seconds and `False` once expired.
- `draw(surface)` uses age to draw an expanding burst.

## Run and check

Run from this folder. Start with a few classes and use `-k base` or
`-k player` to run just those tests. Unfinished methods raise
`NotImplementedError`. Run the game once the object methods are ready.

```sh
python -m pip install pygame
python -m unittest discover -s tests -v
python main.py
```

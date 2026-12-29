# Boss content

Create a package under `content/bosses/<boss>/` with an empty `__init__.py`.
Use the same files for each boss as needed.

| File | Owns |
| --- | --- |
| `spec.py` | `npc_ids` and the `spec` built with the boss DSL. Declare named abilities, phases, and how abilities are selected. |
| `mechanics.py` | Scripted combat effects and per-fight state used by the spec. |
| `instance.py` | The `InstanceScript` for entry, spawning, rewards and teardown. A private encounter can use ordinary terrain. |
| `rotations.py` | Authored rotation tables when they are large enough to keep apart from the spec. |

The NPC content loader discovers the spec. The plugin loader discovers the
instance script. NPC stats and drops still belong to the NPC content files.

[Vorkath](vorkath/spec.py) is the example for a swing-driven boss. His spec
sets the attack rate, weighted attacks, and forced specials.
[Zulrah](zulrah/spec.py) is the example for an instance-driven timeline. Her
phase entry abilities use `Run` and `Wait`, and the encounter binds the
timeline to the player and arena through `start_instance_encounter`.

See [instance controls](../../docs/evidence/houses-and-instances.md#caller-and-removal-review)
for private areas versus copied zones and the [combat plan](../../docs/plans/combat.md#phase-e-npc-definitions)
for shared NPC data review.

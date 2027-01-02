# Run energy

The server keeps 0–10,000 hundredths of a percent. The orb shows whole
percent, so **0% on screen can still pay for a final run**. Actual zero
turns off run, clears Ctrl and preserves the route and Follow target.
Recovery never switches run back on.

## From click to recovery

1. [Input](../../engine/process/player_input_process.py), interactions and
   [Follow](player-follow.md) select the route and optional Ctrl override.
   [Movement](../../engine/game/movement.py) rejects enabling run at zero
   and resends varp 173 to correct the client's optimistic toggle.
2. Count validated steps before arrival callbacks. Two steps cost energy,
   even when their endpoint fits a single walking delta. Encode that traversal
   before exhaustion changes the next one. A blocked second step costs nothing.
3. [Player main](../../engine/process/player_main_process.py) clears the run
   flag before queues and finishes energy after areas. Standing, walking and
   interaction ticks without movement recover once unless delayed. Protected
   course walks pause recovery. [Bots](../../api/cheat/bot.py) run the same
   calculation every tick, including idle turns.
4. [Rates](../../api/stats/run_energy.py) use current Agility A and carried
   kilograms W clamped to 0–64 for drain only. Keep both floors in
   `floor((60 + floor(67 * W / 64)) * (1 - A / 300))`. Apply stamina
   (30% of cost) or the equipped Ring of endurance with at least 500 charges
   (85% of cost), then floor again. Recovery is
   `floor((15 + floor(A / 10)) * (1 + bonus))`.
5. [Object definitions](../../engine/game/obj_type_decoder.py) supply signed
   grams from opcode 75. Before template resolution, the final stack mode
   clears grams for mode 1 (11) and retains them for mode 2 (160).
   [All item IDs](../evidence/cache-readers.md#fixed-width-population-replay)
   gave the same carried load. `_grams` independently ignores notes and
   stackables in backpack and equipment. Use worn weights for boots of
   lightness, penance gloves, spotted and spottier capes and Graceful pieces.
   Truncate the total toward zero in kg. A slot snapshot catches changes
   even after an inventory send has cleared the dirty flag. Weight still
   updates at full energy.
   Graceful hood, top, legs, gloves, boots and cape add 3, 4, 4, 3, 3 and 3
   percent respectively, plus 10 for all six. Agility and plain Max capes
   count for recovery and retain their own weight.

[Stats](../../api/stats/stats.py) clamps and publishes changes for movement,
food, potions, Vile Vigour, Energy Transfer, pools, death and the energy command.
The weight command remains a packet preview. Successful rooftop obstacles
carry half a percent between landings, awarding 1% then 2%. Failed or
interrupted crossings do not advance that sequence.

[Login](../../engine/process/player_login_process.py) sends initial weight
and energy and derives varp 173 from the saved run setting and available
energy. JSON keeps percent, with 100% for old saves lacking energy.
[Stamina](../../content/consumables/stamina.py) saves remaining ticks,
warning state, doubling and the shared UTC daily cape use. A fresh dose
replaces the expiry. Regular and extended doses give 20% for 200 ticks
and 40% for 400 ticks respectively. A charged ring doubles both values,
spending one or two charges. Removing that ring halves the remaining time
once, including after its last charge. Equipment option 2 checks a worn
ring (param 451). Only 24736 is wearable as the charged ring in cache 2796.
The second TSPS identifier 24737 is a bank placeholder. Equipment option 3
on either worn Agility cape (param 452), the held option and Max cape
Features share the daily boost. It restores full energy and gives 100 ticks
without consuming charges. Varbits 25 and 24 carry active
state and remaining ten-tick blocks. Warn at 20 ticks and clear both on expiry.

## Revision 243

Checked the D2 archive (`b32fee1819ce00002c799ceaeaa5325f657f62f7a8be54afe97b00e6d32c4135`)
against the [injected client](revision-upgrade.md#client-archive).
`Client.processServerPackets` (`client.jz(Ldo;B)Z`) reads both packets
big-endian and marks the misc transmit cycle. The client displays the
server values. It does not calculate the cost.

| [Codec](../../net/player_codecs.py) | Reader and destination | Script result |
| --- | --- | --- |
| 14, length 2, ServerPacket.updateRunEnergy (`jo.an`) | Buffer.readUnsignedShort (`ze.ce(B)I`) → Client.energy (`client.jy`) | 3321 divides by 100, 3331 returns raw units |
| 16, length 2, ServerPacket.updateWeight (`jo.ae`) | Buffer.readShortAlias (`ze.cg(I)I`) → Client.weight (`client.jw`) | 3322 returns signed kg |

`Interpreter.handleClientInfoOpcode` (`pr.bu(ILbm;ZB)I`) supplies the
script values. Cache 2796 orb script 447 reads 3321 on misc transmit.
Script 7557 toggles varp 173. The [browser relay](../../net/browser_server.py)
and [decoder](../../web/network/packet/ServerBinaryDecoder.js) feed
[inbound UI](../../web/network/serverConnection/handlers/inboundUi.js).
[ClientOps](../../web/rs/cs2/handlers/ClientOps.js) implements the visible
3321 and 3322 reads. The orb does not need raw opcode 3331.

## Reference and controls

[TSPS](https://github.com/RSPSApp/tsps/tree/825c063264d1a0553c50c3f2382257a672b98ee9/server)
owns the rates in MovementQueue and Player, persistence in PlayerSave and
modifiers in GracefulOutfit, WornWeights, Potions, RingOfEndurance,
Options.SkillCapes and Agility. Its PacketSender combines fields that
[RunEnergy.kt](https://github.com/RSPSApp/tsps/blob/825c063264d1a0553c50c3f2382257a672b98ee9/runelite-gateway/src/main/kotlin/gateway/down/RunEnergy.kt)
splits for RuneLite. Python sends native messages directly. Python keeps its
new-account walking default and counts stamina in 600 ms game ticks.
TSPS defaults to running and uses elapsed milliseconds. No separate scripted
run or bot stride compensation is needed in the current movement paths.

[OpenRune](https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338)
separates pending steps in PlayerMovementProcessor and units in
PlayerRunUpdateProcessor. VileVigourScript also restores energy directly.
Use TSPS rates and exhaustion rules here, without automatic reactivation.

Run `python -m tools.verify tests.test_run_energy tests.test_food tests.test_agility_routes tests.test_teleport tests.test_player_follow tests.test_protocol_interfaces`
with cache 2796. Differential controls against the TSPS methods cover
Agility 0–126, kg −5 through 70, stamina and ring independently and together,
all 64 Graceful combinations and every saved energy unit. For weight,
feed the same decoded cache records to Player.getWeightKg with both
equipment weight handlers and to Python. Compare one item at a time in
the pack, then in its designated equipment slot when present. All 35,077
pack and 6,412 worn whole-kg results matched.

For the native and Chromium loopback control, start at (3240, 3133, 0)
with Agility 1, one rune platebody (1127) in the pack and empty equipment.
Enable run, set energy to 1% at the start of the movement tick and click
(3232, 3133). Both clients received 9 kg and units **100, 32, 0, 15, 30,
45, 60** through arrival. Varp 173 returned to zero. This checks client
state and packets. A visual check can separately confirm the orb, stamina
tint and equipment panel while changing gear.

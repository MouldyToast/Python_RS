# Stage 2D evidence · Tombs of Amascut

Revision 243, cache 2796, Linux, CPython 3.12, Chromium 149 with software WebGL. See the [checkpoint and Windows route](Python_RS-Instance-Implementation-Plan.md#2d-tombs-of-amascut). The scripted measurements identify what changed on this host. They cannot establish Windows acceptance.

## Server work

Each sample follows 15 transitions after admission, through Scabaras, Kephri, nexus, Apmeken, Ba-Ba, nexus, Het, Akkha, nexus, Crondis, Zebak, nexus, both Wardens rooms and the tomb. One player, one party of two, or two simultaneous parties of two. Loaded the same 13 squares before timing. Each transition measures process CPU for dispatch and six queue cycles, including instance reclamation, build selection and NPC encoding. These are fixture cycles with mock writers. They exclude actual waits, networking, full-world simulation, rendering and exit. Only Python's existing room builds ran. Player travel used the controller directly where progression is unfinished.

The old route delivered 15 palettes totalling 7,464 payload bytes per member. The new route delivered 15 ordinary packets totalling 90 bytes. Outputs scaled to 30 and 60 packets for two and four players. Each route ended with no managed sessions.

### Repeated comparison

Two controls, alternating the order of the three builds every repetition. **original** is 96c1f87e, **parent** is e4aabe55 with the concurrent visibility change and **Python_RS** is the Stage 2D candidate. Ten matched repetitions after one warm-up, collecting old fixtures before each sample and leaving collection enabled during the sample. Worst cycle is the largest single measured work slice in all ten routes. All times are milliseconds.

| Build | Players | Individual route CPU totals | Median | Worst cycle |
|---|---:|---|---:|---:|
| Python_RS | 1 | 14.4, 11.6, 15.7, 11.5, 19.3, 11.6, 14.9, 19.9, 9.3, 13.2 | 13.8 | 5.9 |
| Python_RS | 2 | 23.1, 28.4, 22.6, 23.0, 51.1, 33.6, 26.3, 27.2, 28.2, 21.5 | 26.8 | 9.1 |
| Python_RS | 4 | 56.5, 54.9, 45.4, 53.8, 52.4, 57.2, 49.9, 53.4, 53.2, 41.6 | 53.3 | 14.2 |
| parent | 1 | 138.4, 186.8, 204.8, 195.2, 253.3, 196.1, 212.1, 268.7, 199.0, 183.0 | 197.6 | 51.8 |
| parent | 2 | 153.7, 190.5, 199.1, 218.0, 224.2, 204.4, 233.0, 211.1, 248.4, 192.8 | 207.8 | 48.2 |
| parent | 4 | 392.4, 404.2, 577.6, 426.8, 488.5, 528.6, 408.4, 535.5, 618.3, 393.4 | 457.7 | 160.7 |
| original | 1 | 150.8, 135.4, 244.4, 242.8, 271.5, 227.4, 231.7, 234.0, 179.7, 184.6 | 229.5 | 49.5 |
| original | 2 | 159.7, 163.7, 279.1, 199.4, 235.0, 255.9, 250.3, 249.3, 291.0, 231.8 | 242.1 | 53.9 |
| original | 4 | 282.9, 374.4, 525.6, 423.0, 515.3, 542.2, 508.3, 496.3, 602.0, 750.5 | 511.8 | 156.5 |

### Initial comparison

Five repetitions after one warm-up, with ordinary collection across repeated fixture construction. **base** is 011a5fb9. The large isolated spikes justified repeating with collection boundaries and comparing the new branch parent. Both series are retained. Allocation, test mocks and concurrent software rendering affect these samples.

| Build | Players | Individual route CPU totals | Median | Worst cycle |
|---|---:|---|---:|---:|
| Python_RS | 1 | 16.7, 10.5, 9.5, 10.8, 11.0 | 10.8 | 4.6 |
| Python_RS | 2 | 26.1, 47.4, 16.4, 21.5, 24.4 | 24.4 | 9.2 |
| Python_RS | 4 | 50.7, 33.5, 152.1, 172.2, 202.6 | 152.1 | 163.6 |
| base | 1 | 234.2, 189.7, 388.5, 323.3, 174.5 | 234.2 | 142.0 |
| base | 2 | 247.5, 328.6, 143.3, 168.2, 1323.0 | 247.5 | 505.7 |
| base | 4 | 772.7, 371.7, 381.6, 695.4, 404.1 | 404.1 | 166.2 |
| original | 1 | 231.4, 278.1, 179.5, 466.7, 165.1 | 231.4 | 229.7 |
| original | 2 | 264.9, 287.8, 159.8, 228.7, 141.3 | 228.7 | 53.0 |
| original | 4 | 508.9, 535.3, 323.8, 320.4, 281.1 | 323.8 | 147.3 |

## Connected native and WebGL checks

One revision 243 native socket and one Chromium connection to the same live server ran separate solo raids. Each pair used fresh server and browser processes and the same route. Order was candidate first on pairs 1, 3 and 5, control first on 2 and 4. The control used 011a5fb9. The candidate incorporated e4aabe55 after the first visit. Later cleanup and guarded Wardens follow-up changes were covered by the final test run. The underlying client visibility change, random spread, varying cold loads and shared CPU pressure limit exact matching. The fifth control was repeated after a Chromium target crash. An initial full verification also lost its Chromium target during the returning login check while probes overlapped. Neither crashed visit was scored.

The probe recorded the browser clock at action dispatch. The first-frame proxy requires the correct tile and plane, unmasked local draw with a resident mesh, and server fade release. The tomb also requires the guide at the actor draw call. This does not measure compositor presentation or prove that a click has already been accepted. Original controls have no room fade. Candidate room changes wait four game ticks to move, then two to reveal the HUD. The clock phase varies within a 600 ms tick. The intentional wait is included. Exit has no such delay.

### First qualifying frames

Individual times in milliseconds, followed by median and range. The unchanged pre-edit control and repeat measured first local draws of 1998/1879 ms at the nexus, 1734/1544 at Scabaras, 1726/1651 at Zebak, 1436/1350 at Akkha, 1721/2025 at the tomb and 1100/914 outside. These earlier draws did not gate on the guide.

| Build | Destination | Pair 1 through 5 | Median (range) |
|---|---|---|---:|
| base | nexus | 2210, 2211, 2158, 2542, 2440 | 2211.2 (2157.7–2541.7) |
| base | scabaras | 1642, 1703, 1815, 2620, 1674 | 1703.4 (1642.4–2619.7) |
| base | zebak | 1849, 2078, 1746, 2919, 1433 | 1849.0 (1432.9–2919.3) |
| base | akkha | 1200, 1622, 1558, 2395, 1553 | 1557.7 (1199.9–2395.0) |
| base | tomb | 1896, 1797, 2058, 3081, 2647 | 2057.7 (1797.0–3080.7) |
| base | exit | 651, 727, 975, 1129, 1523 | 975.0 (650.8–1523.0) |
| Python_RS | nexus | 3581, 3584, 3352, 4694, 3689 | 3584.0 (3352.5–4693.5) |
| Python_RS | scabaras | 3342, 3388, 3877, 3549, 3620 | 3549.2 (3342.5–3877.0) |
| Python_RS | zebak | 3349, 3384, 3408, 3636, 3941 | 3408.5 (3348.8–3941.1) |
| Python_RS | akkha | 3369, 3362, 3287, 3608, 3374 | 3369.0 (3286.9–3608.0) |
| Python_RS | tomb | 3385, 3383, 3573, 3336, 3711 | 3385.0 (3335.9–3711.2) |
| Python_RS | exit | 979, 928, 1049, 1625, 1557 | 1049.3 (927.9–1624.9) |

| Destination | Candidate minus control, ms | Median difference |
|---|---|---:|
| nexus | +1371, +1373, +1195, +2152, +1249 | 1371 |
| scabaras | +1700, +1684, +2062, +930, +1946 | 1700 |
| zebak | +1500, +1305, +1663, +717, +2508 | 1500 |
| akkha | +2169, +1740, +1729, +1213, +1821 | 1740 |
| tomb | +1490, +1586, +1516, +255, +1064 | 1490 |
| exit | +328, +201, +74, +496, +34 | 201 |

### Per visit

One native rebuild per listed destination. The first column of times shows fade release or the immediate control sample, then the first qualifying frame, in ms. **Jobs** counts posted loads of all kinds and the subset carrying instance input. **Ticks** shows sampled live server cycles and their median/maximum work in ms. **Frames** shows eligible draw rate per second, median/p95/p99/maximum gaps in ms and counts above 16.67/33.33 ms. These cutoffs are reference intervals. The headless host does not establish a physical refresh rate. Short visits sample roughly two seconds of early frames. **Resources** shows map eviction events and coarse JS heap MB at the end of the sample. Heap includes the harness, can vary with collection and excludes GPU memory.

| Visit | Room | Ready / frame | Bytes | Jobs | Ticks | Frames | Resources |
|---|---|---:|---:|---:|---|---|---:|
| Control 1 | nexus | 38 / 2210 | 300 | 5/5 | 7 · 2.8/7.3 | 38.9 · 18/63/144/144 · 51/18 | 0 / 167 |
| Control 1 | scabaras | 30 / 1642 | 456 | 6/5 | 6 · 3.0/11.4 | 45.6 · 17/40/58/58 · 63/7 | 0 / 167 |
| Control 1 | zebak | 30 / 1849 | 456 | 6/5 | 6 · 3.2/6.0 | 41.1 · 17/57/73/73 · 54/14 | 0 / 167 |
| Control 1 | akkha | 31 / 1200 | 508 | 6/5 | 6 · 4.3/11.1 | 37.9 · 17/68/80/80 · 54/23 | 0 / 167 |
| Control 1 | tomb | 60 / 1896 | 508 | 7/5 | 6 · 2.6/16.5 | 27.3 · 17/116/118/118 · 36/20 | 0 / 167 |
| Control 1 | exit | 11 / 651 | 6 | 3/0 | 5 · 2.8/2.9 | 29.0 · 31/106/148/148 · 49/19 | 0 / 167 |
| 2D 1 | nexus | 3543 / 3581 | 6 | 3/0 | 9 · 5.7/10.6 | 30.7 · 25/70/234/234 · 42/25 | 6 / 322 |
| 2D 1 | scabaras | 3334 / 3342 | 6 | 2/0 | 9 · 2.6/13.8 | 34.5 · 28/59/93/93 · 57/22 | 1 / 322 |
| 2D 1 | zebak | 3345 / 3349 | 6 | 3/0 | 9 · 4.0/5.7 | 35.3 · 28/58/117/117 · 53/17 | 2 / 322 |
| 2D 1 | akkha | 3353 / 3369 | 6 | 1/0 | 9 · 4.2/11.8 | 27.1 · 36/71/120/120 · 46/36 | 3 / 322 |
| 2D 1 | tomb | 3377 / 3385 | 6 | 1/0 | 9 · 4.2/11.6 | 23.8 · 47/59/115/115 · 41/29 | 1 / 322 |
| 2D 1 | exit | 2 / 979 | 6 | 2/0 | 5 · 2.9/7.1 | 32.8 · 18/62/156/156 · 48/18 | 1 / 322 |
| Control 2 | nexus | 20 / 2211 | 300 | 5/5 | 7 · 2.1/10.5 | 37.0 · 18/73/83/83 · 47/21 | 0 / 167 |
| Control 2 | scabaras | 31 / 1703 | 456 | 6/5 | 6 · 3.0/7.0 | 40.0 · 18/58/85/85 · 51/14 | 0 / 167 |
| Control 2 | zebak | 31 / 2078 | 456 | 6/5 | 7 · 2.9/5.9 | 44.6 · 17/49/59/59 · 60/9 | 0 / 167 |
| Control 2 | akkha | 37 / 1622 | 508 | 6/5 | 6 · 4.2/16.1 | 34.0 · 19/79/102/102 · 47/23 | 0 / 167 |
| Control 2 | tomb | 72 / 1797 | 508 | 7/5 | 6 · 3.3/4.9 | 23.7 · 18/117/195/195 · 31/17 | 0 / 167 |
| Control 2 | exit | 12 / 727 | 6 | 3/0 | 5 · 3.1/4.0 | 27.3 · 32/132/175/175 · 49/22 | 0 / 167 |
| 2D 2 | nexus | 3583 / 3584 | 6 | 3/0 | 9 · 4.7/10.2 | 31.8 · 30/65/216/216 · 47/17 | 7 / 103 |
| 2D 2 | scabaras | 3375 / 3388 | 6 | 2/0 | 9 · 2.8/7.1 | 38.2 · 29/35/91/91 · 55/20 | 1 / 103 |
| 2D 2 | zebak | 3367 / 3384 | 6 | 3/0 | 9 · 3.1/10.1 | 25.9 · 37/74/116/116 · 44/35 | 2 / 103 |
| 2D 2 | akkha | 3358 / 3362 | 6 | 1/0 | 9 · 3.0/5.5 | 29.6 · 23/88/110/110 · 40/24 | 3 / 103 |
| 2D 2 | tomb | 3362 / 3383 | 6 | 1/0 | 9 · 2.8/12.8 | 22.6 · 44/105/114/114 · 37/24 | 1 / 103 |
| 2D 2 | exit | 3 / 928 | 6 | 2/0 | 5 · 2.8/5.2 | 28.3 · 31/141/181/181 · 44/21 | 1 / 103 |
| Control 3 | nexus | 41 / 2158 | 300 | 7/5 | 7 · 3.5/8.7 | 31.0 · 18/94/108/108 · 42/25 | 0 / 148 |
| Control 3 | scabaras | 35 / 1815 | 456 | 6/5 | 6 · 3.6/5.8 | 29.1 · 18/83/136/136 · 37/23 | 0 / 148 |
| Control 3 | zebak | 33 / 1746 | 456 | 6/5 | 6 · 2.9/7.3 | 30.0 · 18/90/119/119 · 43/24 | 0 / 148 |
| Control 3 | akkha | 43 / 1558 | 508 | 6/5 | 6 · 3.0/6.6 | 30.5 · 19/91/95/95 · 42/25 | 0 / 148 |
| Control 3 | tomb | 64 / 2058 | 508 | 7/5 | 7 · 3.2/11.6 | 22.2 · 17/163/176/176 · 27/13 | 0 / 148 |
| Control 3 | exit | 15 / 975 | 6 | 3/0 | 5 · 3.2/56.7 | 23.2 · 32/160/284/284 · 37/21 | 0 / 148 |
| 2D 3 | nexus | 3245 / 3352 | 6 | 3/0 | 10 · 6.1/18.1 | 22.1 · 41/96/109/109 · 35/22 | 6 / 322 |
| 2D 3 | scabaras | 3352 / 3877 | 6 | 2/0 | 10 · 3.1/13.8 | 19.2 · 34/139/177/177 · 33/21 | 1 / 322 |
| 2D 3 | zebak | 3317 / 3408 | 6 | 3/0 | 9 · 5.7/35.9 | 15.6 · 63/137/174/174 · 24/17 | 2 / 322 |
| 2D 3 | akkha | 3251 / 3287 | 6 | 1/0 | 9 · 4.4/6.8 | 21.0 · 35/131/132/132 · 32/22 | 3 / 322 |
| 2D 3 | tomb | 3359 / 3573 | 6 | 1/0 | 9 · 6.3/17.8 | 17.2 · 34/153/258/258 · 26/20 | 1 / 322 |
| 2D 3 | exit | 19 / 1049 | 6 | 2/0 | 6 · 2.4/13.4 | 11.5 · 49/253/276/276 · 21/18 | 1 / 322 |
| Control 4 | nexus | 58 / 2542 | 300 | 6/5 | 7 · 4.0/25.8 | 18.8 · 19/100/762/762 · 24/14 | 0 / 167 |
| Control 4 | scabaras | 32 / 2620 | 456 | 6/5 | 8 · 4.1/22.3 | 33.6 · 18/75/83/83 · 44/22 | 0 / 167 |
| Control 4 | zebak | 28 / 2919 | 456 | 6/5 | 8 · 3.0/4.0 | 31.9 · 17/95/285/285 · 40/15 | 0 / 167 |
| Control 4 | akkha | 41 / 2395 | 508 | 6/5 | 8 · 4.3/20.5 | 27.8 · 19/98/153/153 · 36/21 | 0 / 167 |
| Control 4 | tomb | 102 / 3081 | 508 | 7/5 | 8 · 3.5/106.9 | 18.4 · 17/267/378/378 · 24/10 | 0 / 167 |
| Control 4 | exit | 13 / 1129 | 6 | 3/0 | 6 · 2.8/9.2 | 19.6 · 31/159/227/227 · 32/16 | 0 / 167 |
| 2D 4 | nexus | 3574 / 4694 | 6 | 6/0 | 11 · 6.2/32.3 | 19.2 · 40/134/248/248 · 32/23 | 5 / 116 |
| 2D 4 | scabaras | 3200 / 3549 | 6 | 2/0 | 10 · 3.2/8.5 | 21.0 · 32/134/309/309 · 29/18 | 1 / 116 |
| 2D 4 | zebak | 3360 / 3636 | 6 | 3/0 | 10 · 5.9/50.0 | 24.1 · 19/167/225/225 · 32/20 | 2 / 116 |
| 2D 4 | akkha | 3600 / 3608 | 6 | 1/0 | 9 · 3.5/50.1 | 21.2 · 22/147/296/296 · 30/16 | 3 / 116 |
| 2D 4 | tomb | 3324 / 3336 | 6 | 1/0 | 9 · 3.0/63.9 | 20.3 · 34/140/195/195 · 32/22 | 1 / 116 |
| 2D 4 | exit | 2 / 1625 | 6 | 2/0 | 6 · 4.2/5.7 | 28.6 · 26/96/220/220 · 47/12 | 1 / 116 |
| Control 5 | nexus | 55 / 2440 | 300 | 5/5 | 7 · 2.7/6.4 | 34.4 · 17/57/167/167 · 44/26 | 0 / 167 |
| Control 5 | scabaras | 17 / 1674 | 456 | 6/5 | 6 · 2.0/6.4 | 40.1 · 19/47/69/69 · 58/17 | 0 / 167 |
| Control 5 | zebak | 45 / 1433 | 456 | 6/5 | 6 · 2.4/10.7 | 41.5 · 18/56/69/69 · 55/15 | 0 / 167 |
| Control 5 | akkha | 27 / 1553 | 508 | 6/5 | 6 · 3.5/11.1 | 32.2 · 18/81/148/148 · 41/24 | 0 / 167 |
| Control 5 | tomb | 48 / 2647 | 508 | 7/5 | 8 · 6.1/18.6 | 20.0 · 17/203/278/278 · 26/10 | 0 / 167 |
| Control 5 | exit | 24 / 1523 | 6 | 3/0 | 6 · 13.6/28.5 | 16.4 · 35/226/257/257 · 26/18 | 0 / 167 |
| 2D 5 | nexus | 3579 / 3689 | 6 | 7/0 | 9 · 14.5/206.7 | 4.1 · 99/1083/1083/1083 · 7/7 | 5 / 304 |
| 2D 5 | scabaras | 3268 / 3620 | 6 | 2/0 | 10 · 3.5/70.7 | 17.5 · 33/185/203/203 · 24/17 | 1 / 304 |
| 2D 5 | zebak | 3867 / 3941 | 6 | 3/0 | 10 · 3.9/55.4 | 17.3 · 33/159/246/246 · 27/17 | 2 / 304 |
| 2D 5 | akkha | 3071 / 3374 | 6 | 1/0 | 10 · 4.0/29.1 | 15.9 · 46/231/234/234 · 30/21 | 3 / 304 |
| 2D 5 | tomb | 3602 / 3711 | 6 | 1/0 | 9 · 3.6/16.7 | 15.9 · 32/234/268/268 · 28/14 | 1 / 304 |
| 2D 5 | exit | 4 / 1557 | 6 | 2/0 | 7 · 3.0/44.8 | 13.2 · 40/269/292/292 · 24/16 | 1 / 304 |

### All-room route

Separate candidate pass with about one second after readiness. Both sockets visited all 12 rooms and exited. The guide, protected seal, palm and four Wardens actors were observed at the browser draw calls. Native verification covers rebuild bytes and observer tracking. The native harness has no graphical renderer.

| Visit | Room | Ready / frame | Bytes | Jobs | Ticks | Frames | Resources |
|---|---|---:|---:|---:|---|---|---:|
| 2D | nexus | 3279 / 3436 | 6 | 2/0 | 7 · 6.1/27.6 | 10.5 · 69/390/390/390 · 7/6 | 9 / 225 |
| 2D | scabaras | 3217 / 3686 | 6 | 2/0 | 8 · 2.8/21.2 | 31.3 · 22/92/133/133 · 25/5 | 1 / 225 |
| 2D | kephri | 3317 / 3720 | 6 | 1/0 | 8 · 3.4/6.1 | 11.4 · 71/216/216/216 · 8/6 | 2 / 225 |
| 2D | apmeken | 3259 / 3631 | 6 | 1/0 | 8 · 3.2/24.2 | 13.9 · 85/117/117/117 · 12/11 | 1 / 225 |
| 2D | baba | 3429 / 3898 | 6 | 2/0 | 8 · 6.2/38.4 | 32.6 · 30/64/121/121 · 27/10 | 1 / 225 |
| 2D | het | 3285 / 3345 | 6 | 1/0 | 7 · 3.0/15.5 | 24.7 · 31/93/102/102 · 18/11 | 2 / 225 |
| 2D | akkha | 3165 / 3170 | 6 | 1/0 | 7 · 3.0/14.3 | 29.2 · 17/126/131/131 · 18/7 | 1 / 225 |
| 2D | crondis | 3144 / 3933 | 6 | 6/0 | 9 · 3.1/17.0 | 30.4 · 18/103/116/116 · 19/8 | 1 / 225 |
| 2D | zebak | 3577 / 4390 | 6 | 3/0 | 9 · 4.3/9.6 | 24.8 · 25/127/130/130 · 16/8 | 3 / 225 |
| 2D | wardens1 | 3563 / 4563 | 6 | 1/0 | 9 · 3.6/18.2 | 27.3 · 17/176/341/341 · 14/4 | 3 / 225 |
| 2D | wardens2 | 3312 / 4879 | 6 | 3/0 | 10 · 3.7/20.4 | 31.6 · 20/114/129/129 · 21/9 | 1 / 225 |
| 2D | tomb | 3371 / 3400 | 6 | 1/0 | 7 · 6.8/58.8 | 33.4 · 20/79/121/121 · 25/7 | 2 / 225 |
| 2D | exit | 21 / 1406 | 6 | 2/0 | 4 · 4.3/23.6 | 13.6 · 72/154/154/154 · 12/10 | 1 / 225 |

### One party with a late browser follower

A native leader moved first. On Scabaras entry only the leader was pinned, while on departure the browser follower retained the pin until moving. A direct room change selected Zebak, then the registered crystal started combat. The follower’s first draw with body 11730 and tail 11731 was 370 ms after the crystal action, with no new root rebuild. The last departure left zero sessions and both players back at range 15. This separate run overlapped other software rendering. Scabaras and Zebak samples split at three seconds after the qualifying draw, with up to ten seconds after that. The combat sample includes only frames at the original landing tile with both actors and ends when that condition stops holding.

| Condition | Total to first frame, ms | First 3 s | Following interval | Following interval sampled, s |
|---|---:|---|---|---:|
| nexus | 3706 | 17.1 · 18/231/544/544 · 20/12 | — | 0.00 |
| scabaras | 3668 | 16.6 · 52/128/301/301 · 39/33 | 10.4 · 90/246/329/421 · 85/78 | 9.84 |
| zebak | 5446 | 6.8 · 70/494/500/500 · 19/16 | 14.4 · 50/191/361/371 · 114/98 | 9.75 |
| fight | 370 | 18.1 · 40/160/252/252 · 29/21 | — | 0.00 |
| exit | 823 | 31.0 · 27/66/170/170 · 46/17 | — | 0.00 |

### Isolated Scabaras repeat

The early frame-rate difference warranted a separate comparison on the final visibility revision. Ran the parent first and the final candidate second, after verification, with no other browser probe. Same software renderer, native peer and browser connection. Each entry used a fresh server, with the nexus preceding Scabaras. The table uses the gap and rate definitions above. A single isolated pair cannot establish a hardware regression or acceptance.

| Build | First eligible frame, ms | First 3 s | Next 10 s | Sampled later interval, s | Server p50/p95/max, ms |
|---|---:|---|---|---:|---:|
| parent | 1852 | 35.6 · 25/64/101/113 · 82/17 | 30.2 · 30/62/101/158 · 258/92 | 9.93 | 2.8/15.3/44.8 |
| Python_RS | 3358 | 32.2 · 30/59/89/89 · 79/31 | 29.3 · 30/72/138/176 · 245/95 | 9.93 | 2.8/6.3/7.1 |

### Interpretation

The work removed from every ordinary raid transition is measurable. The full journey also gains an intentional delay. The short runs show more ordinary map eviction events, variable memory readings and substantial software frame gaps. They do not isolate a GPU effect. No client renderer, quality settings or culling thresholds were tuned. The Windows comparison must verify camera and detail parity, adjacent gameplay, successful clicks, actual presentation, stable three- and ten-second samples, cancellations, retained CPU/GPU resources and frame tails. The timings do not establish that the new flow is faster end to end.

## Per-file audit

Paths are relative to the project root. Counts are additions and deletions against e4aabe55. This evidence file is the additional report.

| File | Added | Removed | Change |
|---|---:|---:|---|
| [api/instances/instance_kill_timer.py](../api/instances/instance_kill_timer.py) | 1 | 1 | Remove the server-owned encounter exception from kill timing. |
| [api/instances/instance_manager.py](../api/instances/instance_manager.py) | 65 | 216 | Use a single private roster, resolve active connections and retry failed teardown. |
| [api/instances/instance_menus.py](../api/instances/instance_menus.py) | 1 | 4 | Recheck admission on arrival for all menu entries. |
| [api/instances/instance_npcs.py](../api/instances/instance_npcs.py) | 2 | 6 | Spawn directly on the encounter plane in the private area. |
| [api/instances/instance_region.py](../api/instances/instance_region.py) | 0 | 5 | Remove unused inverse coordinate translation. |
| [api/instances/instance_script.py](../api/instances/instance_script.py) | 6 | 43 | Consolidate real-map admission and exit handling. |
| [api/instances/instance_session.py](../api/instances/instance_session.py) | 11 | 41 | Remove copied occupancy and region state, retain owner and live players. |
| [api/instances/instance_settings.py](../api/instances/instance_settings.py) | 3 | 13 | Replace encounter templates with area boundaries and optional viewer pins. |
| [api/instances/room_npc.py](../api/instances/room_npc.py) | 5 | 5 | Bind one NPC life to a current room predicate. |
| [content/bosses/jad/instance.py](../content/bosses/jad/instance.py) | 0 | 1 | Remove copied Fight Caves configuration. |
| [content/bosses/kbd/instance.py](../content/bosses/kbd/instance.py) | 0 | 1 | Remove copied KBD configuration. |
| [content/bosses/toa/crondis_acid.py](../content/bosses/toa/crondis_acid.py) | 4 | 6 | Use original Crondis statue and projectile tiles, select present viewers. |
| [content/bosses/toa/crondis_crocodiles.py](../content/bosses/toa/crondis_crocodiles.py) | 2 | 2 | Check active-room targets and original positions. |
| [content/bosses/toa/crondis_palm.py](../content/bosses/toa/crondis_palm.py) | 4 | 2 | Bind the palm to the room and its current viewers. |
| [content/bosses/toa/crondis_spears.py](../content/bosses/toa/crondis_spears.py) | 15 | 17 | Read square 15698 in packed order and restrict animations to the room. |
| [content/bosses/toa/crondis_waterfalls.py](../content/bosses/toa/crondis_waterfalls.py) | 8 | 9 | Use private water source edits at original tiles. |
| [content/bosses/toa/encounter.py](../content/bosses/toa/encounter.py) | 1 | 3 | Validate the raid, active room, game state and attempt. |
| [content/bosses/toa/het_seal.py](../content/bosses/toa/het_seal.py) | 2 | 1 | Bind the seal to the current room. |
| [content/bosses/toa/instance.py](../content/bosses/toa/instance.py) | 223 | 174 | Own the raid, member arrivals, transfers, cleanup, retries and tracking. |
| [content/bosses/toa/nexus.py](../content/bosses/toa/nexus.py) | 6 | 6 | Keep door changes local and reject a stale delayed unlock. |
| [content/bosses/toa/toa_mechanics.py](../content/bosses/toa/toa_mechanics.py) | 22 | 8 | Track each member’s room and original NPC range, and each room’s guide. |
| [content/bosses/toa/toa_scaling.py](../content/bosses/toa/toa_scaling.py) | 3 | 30 | Align spawn and spread, remove copy chunks and dead viewport settings. |
| [content/bosses/toa/toa_travel.py](../content/bosses/toa/toa_travel.py) | 118 | 36 | Handle protected fades, independent travel, late confirmations and Wardens destinations. |
| [content/bosses/toa/wardens.py](../content/bosses/toa/wardens.py) | 4 | 2 | Reject outdated group retries after a wipe. |
| [content/bosses/vorkath/instance.py](../content/bosses/vorkath/instance.py) | 0 | 1 | Remove obsolete Vorkath copy settings. |
| [content/bosses/zulrah/instance.py](../content/bosses/zulrah/instance.py) | 1 | 2 | Use real-coordinate spawning and remove obsolete copy configuration. |
| [content/skills/hunter/hunter.py](../content/skills/hunter/hunter.py) | 4 | 5 | Remove traps for any departing private member. |
| [docs/Python_RS-Instance-Implementation-Plan.md](../docs/Python_RS-Instance-Implementation-Plan.md) | 48 | 14 | Record scope, evidence, remaining controls and Windows route. |
| [engine/game/loc_world.py](../engine/game/loc_world.py) | 5 | 1 | Clear only the departing room’s private clips and changes. |
| [engine/game/zone_updates.py](../engine/game/zone_updates.py) | 2 | 2 | Scope pending event removal to one area. |
| [engine/process/player_build_area_processor.py](../engine/process/player_build_area_processor.py) | 3 | 1 | Resolve pins per viewer when choosing the revision 243 base. |
| [game_server.py](../game_server.py) | 1 | 1 | Construct the manager without a copy backend. |
| [gc_probe.py](../gc_probe.py) | 3 | 3 | Measure ordinary creation and explicit square copies separately. |
| [tests/test_cycle_clock_and_logout.py](../tests/test_cycle_clock_and_logout.py) | 4 | 4 | Use the private manager fixture for cycle and logout checks. |
| [tests/test_food.py](../tests/test_food.py) | 245 | 232 | Exercise raid gameplay with individual arrivals, private state and real NPC tracking. |
| [tests/test_instance_menus.py](../tests/test_instance_menus.py) | 103 | 159 | Exercise menu entry, payment, cancellation and identity with private fixtures. |
| [tests/test_instance_scenery.py](../tests/test_instance_scenery.py) | 9 | 10 | Check packed Crondis strip order across independent views. |
| [tests/test_instance_swap.py](../tests/test_instance_swap.py) | 344 | 165 | Cover the 12 rooms, timing, split membership, isolation, rollback and failure retries. |
| [tests/test_jad.py](../tests/test_jad.py) | 3 | 4 | Exercise private Fight Caves lifecycle without the copy backend. |
| [tests/test_kbd.py](../tests/test_kbd.py) | 3 | 4 | Exercise the two KBD entry paths with the private manager fixture. |
| [tests/test_logout_failures.py](../tests/test_logout_failures.py) | 1 | 1 | Update the logout failure fixture. |
| [tests/test_parallel_world.py](../tests/test_parallel_world.py) | 7 | 8 | Exercise diagnostic copy, free and probe reporting on prepared terrain. |
| [tests/test_private_area.py](../tests/test_private_area.py) | 4 | 6 | Update shared membership and recovery assertions. |
| [tests/test_world_isolation.py](../tests/test_world_isolation.py) | 1 | 1 | Use independent managers without encounter allocators. |
| [tests/test_zulrah_encounter.py](../tests/test_zulrah_encounter.py) | 9 | 9 | Check the surviving private spawn path and pier flow. |

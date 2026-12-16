# Episode 01 — Production Asset Manifest
Version: 0.1
Branch: wu-zetian-episode01-origin
Status: planning specification; no asset is considered approved until its rendered preview is reviewed.

## 1. Identity and age continuity

| Asset ID | Identity | Required variants | Used in sequences |
|---|---|---|---|
| WZ-01A | Wu Zhao | infant (624) | birth |
| WZ-01B | Wu Zhao | child, about 5 | early family scenes |
| WZ-01C | Wu Zhao | older child, 8–10 | study and household scenes |
| WZ-01D | Wu Zhao | adolescent, about 11 | 635 illness/death scenes |
| WZ-01E | Wu Zhao | entrant, about 14 | departure and palace scenes |
| WZ-02 | Lady Yang | adult, one consistent identity; age-adjusted wardrobe/hair only if justified | all family periods |
| WZ-03A/B | Wu Shihuo | healthy adult; weakened/ill 635 variant | family and illness |
| WZ-04 | Wu Yuanching | one adult identity | household tension |
| WZ-05 | Wu Youyuanshuang | distinct adult identity | household tension |
| WZ-06 / WZ-07 | unnamed sisters | separate identities; age not to be invented beyond scene needs | family, departure |
| WZ-08 | household steward | one identity | records and household transition |
| WZ-09 | palace messenger/clerk | one identity | palace summons |
| WZ-10 | senior palace attendant | one identity | palace threshold |
| WZ-11A-D | household attendants | four non-duplicate crowd identities | house/crowd |
| WZ-12A-D | gate guards/staff | four non-duplicate crowd identities | Chang'an/palace |
| WZ-13 | Emperor Taizong | optional distant silhouette/profile only | final sequence, optional |

**Identity rule:** WZ-01A through WZ-01E must read as the same person at different ages. Do not simply scale one adult mesh down. Keep face landmarks, eye colour, and identity palette consistent while using age-appropriate body proportions.

## 2. Environment set IDs

| Set ID | Environment | Required build |
|---|---|---|
| SET-01 | family house exterior/courtyard | timber architecture, tiled roof, gate, domestic props |
| SET-02 | family study | low table, writing tools, scrolls, storage |
| SET-03 | women's quarters | screens, textiles, practical household objects |
| SET-04 | family reception room | seating layout, document table, restrained status cues |
| SET-05 | Wu Shihuo sickroom | bed/platform, lamp, screens, medicine vessels |
| SET-06 | mourning courtyard/family hall | subdued fabrics, memorial arrangement, no invented ritual specifics without research |
| SET-07 | country road and travel stops | period-safe cart, terrain, waystation props |
| SET-08 | Chang'an gate and street | 7th-century urban fabric based on dated references |
| SET-09 | temporary city residence | smaller, less affluent domestic interior |
| SET-10 | palace approach/threshold | controlled palace architecture, gate, corridor, guard positions |

## 3. Reusable prop IDs

- PROP-01: writing brush, inkstone, ink, writing surface.
- PROP-02: family scroll/book bundle (visual prop; do not imply a surviving historical book).
- PROP-03: sealed official document and carrying case.
- PROP-04: travel chest and cloth bundle.
- PROP-05: period-appropriate household lamp.
- PROP-06: low tables, stools, screens, storage vessels.
- PROP-07: travel cart and harness.
- PROP-08: palace gate fittings and door hardware.
- PROP-09: restrained hairpins and age-appropriate accessories.
- PROP-10: household account records (fictional readable text must not appear legibly in close-up).

## 4. Animation requirements by character

| Character group | Required motion tests |
|---|---|
| Wu Zhao age variants | idle, walk, stop/turn, sit, look-to-speaker, hand-to-scroll, hand-to-chest, restrained emotional change |
| Lady Yang | walk, sit, fold cloth, hand object to daughter, controlled embrace |
| Wu Shihuo | walk/sit/teach with brush; weakened breathing and small movements for 635 variant |
| Half-brothers | walk, turn, restrained disagreement gestures; no exaggerated villain acting |
| Sisters/attendants | walk, carry/fold objects, simple background interaction |
| Messenger/attendant | approach, stop, bow/greeting gesture, hand over document |
| Guards | idle, short patrol loop, gate-opening support; no combat |

All clothing, hair, sleeves, and accessories must be attached to the correct rig or otherwise validated for collision and deformation. The current primitive clothing proxy is not animation-ready.

## 5. Sequence-to-asset allocation

| Sequence | Core characters | Sets | Hero props |
|---|---|---|---|
| 01 Birth / early Tang | WZ-02, infant WZ-01A, midwife/attendant composite | SET-01, SET-03 | PROP-05, PROP-06 |
| 02 Father and household | WZ-01B, WZ-02, WZ-03A, visitor composite | SET-01, SET-04 | PROP-01, PROP-03 |
| 03 Learning and observation | WZ-01C, WZ-02, WZ-03A, WZ-06/07 | SET-02, SET-03 | PROP-01, PROP-02 |
| 04 Household tension | WZ-01C, WZ-04, WZ-05, WZ-08 | SET-01, SET-04 | PROP-06 |
| 05 Official duties and illness | WZ-01D, WZ-02, WZ-03A/B, clerk composite | SET-04, SET-05 | PROP-03, PROP-05 |
| 06 Death and status shift | WZ-01D, WZ-02, WZ-04/05, WZ-08 | SET-05, SET-06 | PROP-05, PROP-06 |
| 07 Decision to leave | WZ-01D/E, WZ-02, WZ-06/07 | SET-03, SET-09 | PROP-02, PROP-04 |
| 08 Journey / Chang'an | WZ-01E, WZ-02, sisters, road crowd | SET-07, SET-08 | PROP-04, PROP-07 |
| 09 Selection / preparation | WZ-01E, WZ-02, WZ-09, WZ-10, entrants | SET-09, SET-10 | PROP-03, PROP-09 |
| 10 Palace threshold | WZ-01E, WZ-10, WZ-12A-D, optional WZ-13 | SET-10 | PROP-08, PROP-09 |

## 6. Historical and visual validation gates

Before a set or costume is marked approved, attach dated visual references and record:
- source title, author/institution, publication date, and URL;
- what the reference supports (silhouette, material, roof form, gate plan, hair arrangement, etc.);
- what remains uncertain and has therefore been simplified;
- approval status and reviewer note.

Do not use surviving later-dynasty palace buildings as direct evidence for 7th-century Tang interiors. Do not add legible invented inscriptions, rank insignia, or specific ritual choreography without a source review.

## 7. Production gates

1. **Gate A — pipeline proof:** successful Blender render, verified MP4 metadata, and actual still/video artifact.
2. **Gate B — identity proof:** Wu Zhao age lineup and principal cast turnarounds.
3. **Gate C — costume proof:** age- and role-specific costume sheets plus rig/deformation checks.
4. **Gate D — environment proof:** family house, road/Chang'an, and palace look previews.
5. **Gate E — animation proof:** approved motion tests and collision checks.
6. **Gate F — script lock:** expanded timed screenplay and table read; allocated minutes alone do not establish runtime.
7. **Gate G — director approval:** no full episode render before explicit approval of the above.

## 8. Current known limitations

- The current Ara3D export is a young Wu Zhao base proxy, not the complete age lineup.
- The current dress module creates proxy geometry; clothing and hair are not yet rig-weighted or collision-tested.
- The current palace scene is a short camera/environment proof, not a finished palace set or a scene from the completed episode.
- The Colab notebook is currently a GPU preflight/setup notebook, not an end-to-end episode renderer.
- The current screenplay is a draft. It needs a historically reviewed final threshold scene, expanded timed beats, and a read-through before runtime can be claimed.

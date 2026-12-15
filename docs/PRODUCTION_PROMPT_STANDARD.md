# Production Prompt Standard — Multi-Genre Series

## Purpose

This standard governs every image, character, environment, shot, and video-generation prompt in the series platform. The platform must support multiple genres, not assume that every production is historical.

The production roadmap explicitly includes:
- Contemporary and modern series (present-day cities, homes, schools, offices, streets, vehicles, technology, and modern fashion).
- Overpowered protagonists and power-fantasy stories (superhuman abilities, transformations, aura/VFX, destructive scale, supernatural combat, and clear power progression).
- Historical, period, fantasy, science-fiction, action, and mixed-genre productions.

A prompt must follow the selected series bible and scene brief. Never silently impose a historical, modern, realistic, anime, or fantasy style when the user has selected another style.

## 1. Series Bible — mandatory source of truth

Before generating production assets, create or load a Series Bible containing:

- Series title, genre, subgenre, tone, target visual style, and intended audience.
- Time period and location (for example: present-day Tunis, Tang dynasty China, distant future).
- World rules: technology level, magic/supernatural rules, social structure, and physical laws.
- Character roster with stable character IDs.
- Main character identity, motivations, personality, age range, physical description, clothing, accessories, and signature traits.
- Power system: abilities, limits, costs, weaknesses, visual effects, progression stages, and what each power can/cannot do.
- Environment and prop references.
- Continuity rules and prohibited contradictions.

If a required fact is unknown, mark it as unknown and ask for a decision when it materially affects the result. Do not invent a critical canon fact and present it as approved.

## 2. Genre-aware prompt planning

The Prompt Builder must select prompt modules based on the Series Bible and the current shot. Modules may be combined when the series intentionally mixes genres.

### Contemporary / modern module
Specify the exact year or contemporary era, city/country, architecture, street details, vehicles, devices, signage, materials, fashion, hairstyles, and everyday props. Keep technology and clothing consistent with the selected location and time. Do not add historical costumes, fantasy armor, or period architecture unless requested.

### Overpowered / power-fantasy module
Specify the character's power identity and current progression stage. Describe:
- Ability name and exact effect.
- Activation cue, body pose, facial expression, and movement.
- Aura / energy color, shape, density, behavior, and interaction with the environment.
- VFX scale, particles, trails, impact waves, lighting, sound-design intent, and aftermath.
- Power level relative to opponents and surroundings.
- Damage scale and environmental consequences.
- Limits, costs, cooldowns, weaknesses, and continuity with previously established abilities.

Power visuals must communicate the intended strength clearly without changing the character's face, body, costume, or established canon. Do not add random powers, colors, transformations, or weapons.

### Historical / period module
Specify the exact historical period, region, social rank, material culture, clothing construction, hairstyles, architecture, weapons, tools, and transport. Distinguish documented facts from deliberate creative interpretation. Avoid anachronisms unless the story intentionally uses them.

### Fantasy / science-fiction module
Specify the world's technology or magic rules, materials, architecture, species, devices, weapons, visual language, and constraints. Maintain internal consistency across shots.

## 3. Character Bible and identity lock

Every recurring character must have a stable character ID and approved reference package:
- Front, back, profile, and three-quarter views.
- Face close-ups and expression sheet.
- Full-body proportions and silhouette.
- Wardrobe variants, with each variant named and approved.
- Hair, accessories, signature props, and materials.
- For 3D: mesh, topology, UVs, PBR materials, rig, facial controls, and animation tests where supported.

Every prompt must reference the stable character ID and the approved appearance description. A scene may change pose, expression, lighting, or wardrobe only when the shot brief permits it. Do not regenerate a different face or reinterpret the character as a generic model.

## 4. Environment and shot specification

Each shot prompt must define:
- Scene ID and narrative purpose.
- Location, time of day, weather, and environmental conditions.
- Character IDs and approved wardrobe variants.
- Action, blocking, pose, interaction, and emotional intent.
- Camera shot size, angle, lens/framing, movement, and focus.
- Lighting direction, quality, color temperature, and atmosphere.
- Art direction, composition, color palette, and visual style.
- Required props, background elements, and environmental reactions.
- Duration, frame rate, aspect ratio, and output format when generating video.

For action and overpowered scenes, also define readable choreography, spatial continuity, attack direction, impact timing, reaction, and aftermath. Avoid impossible camera or body movement unless the visual style intentionally calls for it.

## 5. Prompt construction format

Build each prompt in this order:

1. Production identity and selected genre/style.
2. Series Bible facts relevant to this shot.
3. Character IDs and locked appearance details.
4. Environment and period/modern-world details.
5. Action and emotional performance.
6. Power/ability specification when relevant.
7. Camera and composition.
8. Lighting, materials, and rendering style.
9. Continuity requirements.
10. Negative constraints and prohibited elements.
11. Technical output requirements.

Use concrete visual language. Replace vague terms such as "epic", "beautiful", "powerful", or "cinematic" with observable details. Include only details that matter to the current shot; do not overload a prompt with unrelated lore.

## 6. Negative prompts and contradiction checks

Negative constraints must be generated from the selected genre, style, character, and shot—not copied as one universal list.

Examples:
- Modern scene: no accidental ancient robes, medieval weapons, obsolete vehicles, or period architecture.
- Historical scene: no modern phones, contemporary logos, modern streetwear, or anachronistic architecture.
- Overpowered scene: no unrequested ability, random aura color, unexplained costume change, inconsistent power scale, or altered character identity.
- All scenes: no extra limbs/fingers, malformed anatomy, duplicated characters, broken perspective, unreadable text, or accidental watermarks when the generator supports these constraints.

Before generation, check for contradictions between the prompt, Series Bible, character references, shot brief, and previous approved shots.

## 7. Generation and approval gates

A generation is a draft until it passes review. Use these gates:

1. **Brief validation:** required story, genre, character, and shot details are present.
2. **Prompt validation:** no missing critical details or contradictions.
3. **Reference validation:** the correct approved character and environment references are attached.
4. **Asset validation:** image/3D/video output matches the requested medium and technical format.
5. **Continuity validation:** identity, wardrobe, location, powers, props, and scene geography remain consistent.
6. **Human approval:** show previews and obtain approval before marking an asset as production-ready.

If a result fails, record the failure category and revise the relevant prompt module. Do not silently accept a failed result or claim that a prompt guarantees perfect output.

## 8. Production record

For every generated asset, save:
- Series ID, scene ID, character IDs, and asset ID.
- Prompt text and negative prompt.
- Prompt-builder version and generation tool/model/version.
- Reference asset IDs.
- Selected genre modules and relevant Series Bible version.
- Generation settings and output file paths.
- Validation results, reviewer decision, and revision history.

This record makes it possible to reproduce, compare, debug, and improve generations later.

## 9. Non-negotiable rule

The platform must serve the story the user chose. It must be equally capable of producing a believable modern city drama, a historical imperial saga, and an overpowered action/fantasy series. The system must never assume the genre from a previous project or from a default character preset. Every new series starts by loading or creating its own Series Bible, and every prompt is built from that series' canon.

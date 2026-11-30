# Character Bible: AI Influencer Master v1

**Status:** LOCKED (approved by owner on 2026-11-30)
**Version:** v1
**RULE #1 (owner's top priority): The character must never look inconsistent, in any image, any video frame, any shot.** Any output where the face, skin or body drifts from the master is rejected, never posted, and never used as a new reference.

**Rule:** The face must not be redesigned, beautified or changed without the owner's explicit approval. Any approved change creates a new version (v2) and never overwrites v1.

### Video production rules (learned from the first failed Kling test)
1. Aspect ratio is always set to **9:16** before generating. A mismatch between the start frame and the output ratio makes the model rebuild the scene and body.
2. Every video gets a **start frame AND an end frame** of our character, both made from the Element.
3. Keep clips short (4–6 s) with simple motion. Split complex choreography into several clips.
4. QC every output at the start, every turn, every cut and the end before accepting it.

---

## 1. Identity source (the authority)

The text in this file is supporting guidance only. The identity source is always the **master image** plus the approved views.

| Item | Value |
|---|---|
| **Master image** | `master_v1/00_MASTER_fullbody.png` |
| Master Higgsfield job ID | `c796c4b3-fe0a-4756-9ae1-ef17833c88fa` (GPT Image 2.6 edit) |
| **Higgsfield Element** | "AI Influencer Master v1", handle `@char_ai-influencer-master-v1_v1`, ID `6d9f52a2-35cc-4fd3-a596-05a77ec5ac2c` |
| Element usage in tool calls | Put `<<<6d9f52a2-35cc-4fd3-a596-05a77ec5ac2c>>>` in the prompt (MCP), or pick it from **@ Elements → My Elements** in the Higgsfield UI |
| **Soul ID** | "AI Influencer Master v1", soul_id `199eb2da-feb7-415c-82b8-6d20b3654bf2`, type soul_2. Trained on 20 approved images (7 master views + 13 from `soul_training_v1/`; t07 is the over-shoulder shot; t09 and t16 excluded for body drift). Use with Soul 2.0 / Soul Cinema. Per the docs it also appears in Elements for Seedance. |

### Approved reference views

| File | Higgsfield job ID | View |
|---|---|---|
| `00_MASTER_fullbody.png` | c796c4b3-fe0a-4756-9ae1-ef17833c88fa | Full body, front, daylight park |
| `01_front_closeup.png` | 0e8d4c3d-af82-45d7-b75c-e1dedb8c3edb | Front close-up, neutral |
| `02_smile_teeth.png` | 57f9712b-1c49-4b1e-b092-3e31e35ce415 | Smile showing teeth |
| `03_three_quarter_A.png` | 06ef1303-aa4a-470b-8f42-6baabadd7904 | 3/4 view |
| `04_three_quarter_B.png` | 6488a941-fb3a-4389-a37e-88c42d83d2d4 | 3/4 view (same side as A; opposite side still needed). Not in the Element. |
| `05_side_profile.png` | 66abe5bb-0db8-4fd5-8477-da30b2572bd2 | Side profile |
| `06_scene_saree.png` | e2f387c1-758c-4c08-9f5a-97449cc0f87d | Full body, emerald saree, indoor daylight |
| `07_scene_city_evening.png` | ab9f8fb1-82b1-4fa8-bfc2-c552feb57d6a | 3/4 length, black dress, evening street |

**Never replace these files with newer generations.** Compare every new output against `00_MASTER_fullbody.png` and `01_front_closeup.png`.

### Lineage
1. Text-to-image candidate: GPT Image 2.6, job `5e93cbc7-f93b-4286-949d-4b88991ad477` (had a cheek mole)
2. Owner-approved edit: mole removed, face subtly sculpted → job `c796c4b3…` = **master**

---

## 2. Persona (fictional)

- Original fictional adult woman, **late 20s (25+)**
- Must be clearly disclosed as a virtual/AI creator on Instagram
- She has no real personal history. Any story is presented as creative storytelling.
- Name and handle: TBD (to be chosen by the owner)

---

## 3. FIXED features (never change)

| Feature | Locked value |
|---|---|
| Face shape | Soft oval with a sculpted, softly V-shaped jawline; high, defined cheekbones; softly rounded chin |
| Eyes | Almond-shaped, slightly lifted outer corners. **Colour: hazel-brown** (reads lighter/greenish in direct sun, dark brown in shade) |
| Eyebrows | Sculpted, arched, dark brown, full |
| Nose | Small, refined, straight bridge, softly rounded tip |
| Lips | Full and well-shaped, defined cupid's bow, lower lip slightly fuller |
| Skin | **Light warm skin, golden-peach undertone.** Natural texture with visible pores. |
| Marks | **No mole, no beauty mark, no tattoos** |
| Apparent age | Late 20s |
| Hair (baseline) | Very long, voluminous, dark brown waves, past the chest, with caramel/honey highlights, centre-to-slight side part |
| Body | Very curvy hourglass: very full heavy bust, narrow waist, very wide hips, full round glutes, thick full thighs, natural soft lower belly, average shoulders, soft arms, average height |

## 4. Elements that MAY vary
Outfits, jewellery, makeup intensity (signature = glam with winged liner), hairstyle *styling* (bun, braid, ponytail) while keeping the colour and hairline, poses, expressions, locations, lighting, camera angles.

## 5. Styling direction
- Signature: gold hoops or jhumkas, thin gold necklace
- Desi glam (sarees, lehengas, anarkalis) plus fitted western looks (bodycon, denim, crop tops)
- Glamour level: bold but Instagram-safe. No explicit content. No lingerie-on-bed framing.

## 6. Voice (if speech is used later)
TBD. Choose once and save as a Higgsfield voice, then reuse the same voice every time.

---

## 7. Reusable prompt blocks

### [IDENTITY REFERENCE]
Always attach the Element (`<<<6d9f52a2-35cc-4fd3-a596-05a77ec5ac2c>>>`) or the master image + `01_front_closeup.png` as image references. The text alone is NOT enough.

### [FIXED CHARACTER DESCRIPTION]
```
exactly the same woman as the reference: soft oval face with a sculpted softly V-shaped jawline and high defined cheekbones, almond-shaped hazel-brown eyes with slightly lifted outer corners, sculpted arched dark brows, small refined straight nose with a softly rounded tip, full well-shaped lips with a defined cupid's bow, light warm skin with a golden-peach undertone, no mole or beauty mark, no tattoos, very long voluminous dark brown wavy hair with caramel highlights, very curvy hourglass figure with a very full bust, narrow waist, very wide hips and thick thighs, late 20s
```

### Scene template
```
[IDENTITY REFERENCE: attach Element / master images]
Use the attached reference as the facial identity and body source. [FIXED CHARACTER DESCRIPTION].
[OUTFIT] ...
[LOCATION] ...
[ACTION / EXPRESSION] ...
[FRAMING / CAMERA] ... e.g. shot on a smartphone at chest height, head to toe in frame
[LIGHTING] ...
[REALISM] Natural skin texture with visible pores, believable facial asymmetry, lifelike eyes, realistic hair strands, anatomically correct hands, realistic fabric folds, true-to-life colour, no airbrushing, no beauty filter, no CGI look.
```
(None of the models used so far has a separate negative-prompt field, so exclusions go inside the prompt.)

---

## 8. Recommended models (tested in this project)

| Use | Model | Why | Cost seen |
|---|---|---|---|
| New scenes, full body | GPT Image 2.6 (high, 2K) + image reference | Best match for this physique and look | ~2 credits/image |
| Face-only edits on an existing image | Seedream 5.5 or GPT Image 2.6 edit | Keeps the rest of the image | ~2 credits |
| Video | Seedance 2.0 with the Element (`@` → My Elements) | Element support confirmed in the tool interface | check the quote before running |
| Not recommended | Nano Banana Pro (body came out slim), Soul 2.0 without Soul ID (face changes every time) | | |

---

## 8b. Soul ID test log
| Date | Test | Result |
|---|---|---|
| 2026-11-30 | Face close-up (87353ec5) | PASS, clearly the same person; lower face slightly fuller |
| 2026-11-30 | Full body, green satin (c63549b3) | Approved by owner as the BODY REFERENCE |
| 2026-11-30 | Repeat A, black dress 3/4 (2d8ba9ad) | BORDERLINE: bust and hips more exaggerated than the reference |
| 2026-11-30 | Repeat B, white tank + jeans (218cea13) | PASS: close to the reference |

## 9. Consistency checklist (run on every output)
- [ ] Same face shape, jawline and apparent age
- [ ] Same eye shape and spacing; hazel-brown colour
- [ ] Same nose, lips, brows and hairline
- [ ] Skin tone matches after accounting for lighting
- [ ] **No mole appeared**
- [ ] Body proportions match the master
- [ ] Hands, teeth, fabric and products are not distorted
- [ ] Video: check start, middle, end and every head turn for morphing

If an output fails: **reject it** and regenerate from the master references. Never "fix" the character by accepting a drifted face.

## 10. Known open items
1. The opposite-side 3/4 view is still needed (A and B face the same direction).
2. Most new views render the eyes darker than the master. Keep "hazel-brown" in the prompt and check it.
3. Soul ID training: build 20+ consistent images from this set, then train. Paid plan required; confirm that Starter qualifies.

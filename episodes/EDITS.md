# Human edits: LLM drafts → final episodes

`generate_episodes.py` writes raw drafts to `episodes/drafts/`. A human editor read the drafts and made
these small fixes to produce the final scripts in `episodes/`. Nothing else was changed (`diff` the two folders to verify).

| Episode | Draft said | Final says | Why |
|---|---|---|---|
| 1 | हरिश नेगी के अलावा यहाँ किसी के पास चाबी नहीं है (nobody but Harish has a key) | मेरे और हरीश नेगी के अलावा किसी के पास इसकी चाबी नहीं है | **Continuity error:** world rule says Meera *and* Harish have keys. Also fixes the name spelling. |
| 1 | कोई ट्रक नहीं आया था, **मीरा**... तुम खुद **पहिए** पर सो गई थीं | कोई ट्रक नहीं आया था, **दीदी**... तुम खुद **स्टीयरिंग** पर सो गई थीं | **Character voice:** the Caller always calls her "Didi". "पहिए पर" (on the wheel) reads unnaturally. |
| 2 | रेडियो **केशवगंज** | रेडियो **केसरगंज** | **Continuity error:** wrong town name. |
| 2 | हरिश नेगी | हरीश नेगी | Name spelling as in the bible (`name_hindi`). |
| 3 | **कालिया** लैंडलाइन | **काली** लैंडलाइन | Typo. |

The checker (prompt v1) was run on the unedited drafts: see `results/continuity_drafts_v1.json`.
It caught **none** of the three real continuity problems above (key rule, town name, Caller's "Didi").

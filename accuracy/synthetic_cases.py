"""SYNTHETIC accuracy cases. NOT real audience data and NOT library rows.

Each case is a short hidden-identity / revenge micro-drama script written by us. Every line carries the intensity we
DESIGNED it to have (0.1 = dull small talk or info-dump, 0.5 = ordinary, 0.9 = peak reveal / threat / slap / cliffhanger).
The tool never sees these labels. We compare its per-line attention and its top drop-off against them.
This measures agreement with our own intent on made-up scripts, so it says nothing about real viewers.
"""

D, M, P = 0.1, 0.5, 0.9   # dull, medium, peak

CASES = [
 {"name": "S01_english_dinner_reveal", "hook": "strong", "cliff": "strong", "lines": [
  ("RIYA: Dad, stop. That is the man who paid off your debt.", P),
  ("MR. KAPOOR: This delivery boy? Get out of my house.", P),
  ("ARJUN: Good evening, everyone. Lovely weather today, isn't it?", D),
  ("AUNTY: Yes, yes, the food is very nice. Did you try the paneer?", D),
  ("ARJUN: I did. Thank you for having me.", D),
  ("MR. KAPOOR: You think a few free meals make you family?", M),
  ("ARJUN: [takes a call, whispers] Board meeting moved. Tell them I will join by video.", M),
  ("MR. KAPOOR: Board? Whose board?", P),
  ("ARJUN: The one that owns the building you are standing in.", P),
  ("[Phone buzzes. A headline: ARJUN MEHTA, NEW OWNER OF KAPOOR TOWERS.] RIYA: You knew. All this time.", P)]},
 {"name": "S02_hinglish_slap_open", "hook": "strong", "cliff": "strong", "lines": [
  ("MEERA: Tumne mujhe sabke saamne thappad mara? Bahut bada galat kiya.", P),
  ("VIKRAM: Chup reh. Tu hai kaun? Ek gareeb caterer.", P),
  ("PANDIT: Muhurat ka time ho gaya hai, sab log baith jaiye.", D),
  ("RELATIVE: Haan haan, mithai khaiye, chai pijiye, aaram se.", D),
  ("MEERA: Mere paas ek raaz hai jo tumhe nahi pata.", M),
  ("VIKRAM: Kaisa raaz? Bakwaas mat kar.", M),
  ("MEERA: Yeh jo hotel hai na, uski malkin main hoon.", P),
  ("VIKRAM: Kya? Nahi, yeh jhooth hai!", P),
  ("MANAGER: Madam, aapka order. Sabko bahar nikalna hai?", P),
  ("MEERA: Aaj raat ke baad, tum is shehar mein kisi ko muh nahi dikha paoge.", P)]},
 {"name": "S03_hindi_phone_exposition", "hook": "weak", "cliff": "strong", "lines": [
  ("नेहा: नमस्ते जी, कैसे हैं आप सब? मौसम बड़ा अच्छा है आज।", D),
  ("सास: ठीक हूँ बेटा, तुम बैठो, चाय पियो।", D),
  ("नेहा: [फ़ोन पर] हाँ, मैं बता रही हूँ कि पिछले साल मैंने कंपनी कैसे शुरू की थी, पहले मैंने लोन लिया, फिर दफ़्तर किराये पर लिया।", D),
  ("सास: अच्छा अच्छा, बहुत बढ़िया।", D),
  ("ससुर: यह लड़की हमारे घर की इज़्ज़त मिट्टी में मिला रही है!", P),
  ("नेहा: आपकी इज़्ज़त की क़ीमत मैं पहले ही चुका चुकी हूँ।", M),
  ("ससुर: क्या मतलब?", M),
  ("नेहा: आपका घर, आपकी दुकान, सब मेरे नाम पर है। कल सुबह तक खाली कर दीजिए।", P),
  ("सास: नहीं! तुम ऐसा नहीं कर सकती!", P),
  ("[दरवाज़े पर वकील। कैमरा चेहरे पर कट।]", P)]},
 {"name": "S04_english_slow_all_exposition", "hook": "weak", "cliff": "weak", "lines": [
  ("NARRATOR: Our story begins in a quiet town where people go about their daily lives.", D),
  ("TARA: Good morning. I hope you slept well. The weather is lovely.", D),
  ("NEIGHBOUR: Good morning, Tara. Yes, lovely. Have you eaten breakfast?", D),
  ("TARA: I had some toast. How is your family?", D),
  ("NEIGHBOUR: They are fine, thank you. How is yours?", D),
  ("NARRATOR: Tara worked at the bank. She had worked there for six years.", D),
  ("TARA: I should go to work now. Goodbye.", D),
  ("NEIGHBOUR: Goodbye. Have a nice day.", D),
  ("NARRATOR: And so the day went on, like every other day.", D)]},
 {"name": "S05_english_threat_ladder", "hook": "strong", "cliff": "strong", "lines": [
  ("DEV: You have until midnight to sign, or your sister's wedding ends tonight.", P),
  ("ANAYA: You are bluffing. You are a driver, Dev.", M),
  ("DEV: [slides a folder] That is the contract for your family's loan. Read the last page.", M),
  ("ANAYA: The owner's signature... it is yours?", P),
  ("DEV: I never told you my real name.", P),
  ("ANAYA: Please. Anything but the wedding.", M),
  ("DEV: Then tell me who ordered my father's accident.", P),
  ("ANAYA: [silence, then whispers] Your uncle.", P),
  ("DEV: Thank you. Now watch what happens to him.", P)]},
 {"name": "S06_hinglish_filler_middle", "hook": "strong", "cliff": "weak", "lines": [
  ("KABIR: Yeh dekho, tumhari asli pehchaan sabko pata chal gayi.", P),
  ("SIMRAN: Nahi, yeh sab jhooth hai, Kabir!", P),
  ("MAA: Beta, khana kha lo, thanda ho jayega.", D),
  ("KABIR: Maa, abhi nahi. Maa, aap baithiye.", D),
  ("MAA: Pehle thoda paani pi lo. Phir baat karte hain.", D),
  ("SIMRAN: Main thodi der mein aati hoon.", D),
  ("KABIR: Theek hai. Chalo, kal baat karte hain.", D),
  ("MAA: Haan, kal subah. Abhi sab so jaiye.", D)]},
 {"name": "S07_english_cold_open_reversal", "hook": "strong", "cliff": "strong", "lines": [
  ("[Courtroom. The judge slams a gavel.] JUDGE: Mr. Rao, you are the owner of Rao Textiles?", P),
  ("MR. RAO: I am.", M),
  ("LAWYER: Then explain why the cleaning lady has your signature on every contract.", P),
  ("MR. RAO: She... she forged it.", M),
  ("LAWYER: Your Honour, the lady is Mrs. Devi Rao. His first wife. Whom he declared dead eleven years ago.", P),
  ("DEVI: [steps out of the crowd] Hello, Ramesh.", P),
  ("MR. RAO: No. No, this is not possible.", P),
  ("JUDGE: Bailiff, lock the doors.", P)]},
 {"name": "S08_english_monologue_then_hit", "hook": "weak", "cliff": "strong", "lines": [
  ("ISHA: Let me explain how the company was structured. First there was a holding company, then three subsidiaries, then a trust, and the trust owned a foundation that held the shares.", D),
  ("ISHA: The foundation was created in two thousand twelve for tax reasons, and over the following years the structure was amended several times by the accountants.", D),
  ("BOARD MEMBER: Ms. Isha, with respect, why are we hearing this?", M),
  ("ISHA: Because the trust's last beneficiary is sitting in this room.", P),
  ("BOARD MEMBER: Who?", M),
  ("ISHA: [points at the chairman] You, Mr. Chairman. Your mother's name is on the first page.", P),
  ("CHAIRMAN: [drops his pen] That document was burned.", P),
  ("ISHA: I kept a copy. And so did the police.", P)]},
 {"name": "S09_tamil_hidden_heir", "hook": "strong", "cliff": "strong", "lines": [
  ("KAVYA: நீ இந்த வீட்டுக்கு வேலைக்காரன் தான், ஞாபகம் இருக்கட்டும்!", P),
  ("ARUN: சரி அம்மா. நான் போய் தேநீர் கொண்டு வருகிறேன்.", D),
  ("SELVI: வணக்கம், எல்லோரும் சாப்பிட்டீர்களா? வானிலை நன்றாக இருக்கிறது.", D),
  ("KAVYA: [சிரித்து] அவன் யார் தெரியுமா? ஒரு அனாதை.", M),
  ("ARUN: [தொலைபேசியில்] நிறுவனத்தின் பங்குகளை நாளை வெளியிடுங்கள்.", P),
  ("KAVYA: என்ன? நிறுவனம்? யாருடைய நிறுவனம்?", P),
  ("ARUN: என் தந்தையின் நிறுவனம். இன்று முதல் என் பெயரில்.", P),
  ("[அனைவரும் அதிர்ச்சியில் உறைகிறார்கள். கேமரா அருணின் முகத்தில்.]", P)]},
 {"name": "S10_english_one_good_beat_in_fluff", "hook": "weak", "cliff": "weak", "lines": [
  ("LILY: Hi everyone. Thank you for coming to my birthday dinner.", D),
  ("GUEST: Happy birthday. The cake looks amazing.", D),
  ("LILY: Thank you. Please have some juice.", D),
  ("GUEST: Thank you. It is a lovely house.", D),
  ("WAITER: [whispers to Lily] The man at table four is the one who sank your father's company.", P),
  ("LILY: Thanks. Keep serving.", M),
  ("GUEST: Is the cake chocolate?", D),
  ("LILY: Yes. Please take a slice.", D),
  ("GUEST: Delicious. Thank you again.", D)]},
]

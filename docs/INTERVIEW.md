# RescueGap interview practice

## 1. RescueGap kis problem ko solve karta hai?

Flood ke baad koi building dry ho sakti hai, phir bhi uske bahar jaane ke saare raaste band ho sakte hain. RescueGap satellite images se flooding estimate karta hai aur road network par check karta hai ki kaunsi buildings ka raasta gaya. Ye historical simulation hai.

## 2. “Cut off” ka exact matlab kya hai?

Tile satellite image ka ek chhota hissa hai. Agar building se pehle tile ke edge tak road se jaa sakte the aur flood ke baad koi open path nahi bacha, toh building cut off hai. Jinka pehle se raasta nahi tha unhe count nahi karte. Tile ke bahar hospital tak pahunchna verify nahi hua.

Code dekho → [Access.isolated](../rescuegap/graph.py)

## 3. AI kya predict karta hai aur graph kya karta hai?

Same pretrained ResNet-34 flood ke pehle aur baad ki images se features nikaalta hai. Original model mein encoder frozen hai. U-Net style decoder roads aur buildings ke flood scores predict karta hai. Graph flooded roads ko blocked maan kar check karta hai ki raasta bacha ya nahi. App pehle se calculate kiye hue results dikhata hai.

Code dekho → [Image preparation](../rescuegap/prepare.py) · [Decoder](../rescuegap/train.py) · [Web build](../web/build.mjs)

## 4. Building ko road se kaise joda aur route kaise check kiya?

Building ke centre se 60 metre ke andar nearest road lete hain. NetworkX MultiGraph mein road endpoints nodes hain aur road segments edges hain. Do nodes ke beech parallel roads alag rehti hain. Code saare exits se start karke open roads follow karta hai. Building ki apni attached road bhi open honi chahiye.

Code dekho → [Building attachment](../rescuegap/evaluate.py) · [Access.reachable](../rescuegap/graph.py)

## 5. Data leakage kaise avoid kiya?

Original model ko 65 German tiles par train kiya. Alag 19 German tiles se checkpoint aur road aur building ke cutoffs choose kiye. Dono cutoffs 0.85 aaye. Louisiana ke dono groups evaluation ke liye the. Dono same region aur same flood se hain aur ab dono ke scores dekh chuke hain. Agle model ke liye naya event test karna better hoga.

Code dekho → [Pilot split](../rescuegap/data.py) · [New tiles](../rescuegap/phase3_data.py) · [Saved selection](../examples/phase3/selection.json)

## 6. Precision, recall aur F1 ka matlab kya hai?

Original 64 Louisiana tiles par road method ne 145 cases sahi pakde aur 102 false alarms diye. Precision poochta hai, “Jo alerts diye, unmein kitne sahi the?” Yahan 58.7%. Recall poochta hai, “Reference ke 664 cases mein se kitne mile?” Yahan 145, yaani 21.8%. F1 precision aur recall ka harmonic mean hai. Yahan 31.8%.

Code dekho → [Metric calculation](../rescuegap/evaluate.py) · [Counts se F1 verify karo](REPRODUCE.md#check-the-louisiana-comparison)

## 7. Kya simpler method better tha?

Kaunse tiles par, ye batana zaroori hai. Simpler method har predicted flooded building ko cut off maanta hai. Dono rows mein AI model same hai.

| Louisiana group | Road F1 | Building-only F1 |
| --- | ---: | ---: |
| Original 64 tiles | 31.8% | **38.1%** |
| Pehle unused 64 tiles | **40.6%** | 36.9% |

Doosre group mein simpler method ne 21 extra cases sahi pakde, par 170 extra false alarms diye. Isse uski precision itni giri ki road method ka F1 higher raha. Ek group dekhkar overall winner bolna galat hoga.

Evidence dekho → [Dono groups ke counts](RESEARCH.md#which-method-had-higher-f1)

## 8. Tile 2-18-60 par model ki galti kya thi?

AI ne 77 mein se 41 buildings ko cut off bataya aur unmein se 16 ko dry bola. SpaceNet mein saari 77 flooded marked hain. Marked roads se simulation chalaya toh saari 77 cut off nikli. Un 16 ka access estimate sahi tha, dry prediction galat tha. Baaki 36 access losses miss hue.

Code dekho → [Opening tile test](../tests/test_demo_claims.py)

## 9. Road pairs ko saath mein kyun test karte ho?

Agar ek hi route par do roads band hain, toh sirf ek kholne se route adhura reh sakta hai. German tile `0-40-61` par `R057` akele kholne se 3 buildings reconnect hoti hain. `R056` aur `R057` saath kholne se 9 reconnect hoti hain. Inmein 6 ko dono roads chahiye thi. Ye simulated result hai.

Code dekho → [Access.rank](../rescuegap/graph.py) · [German tile](../examples/0-40-61.geojson)

## 10. Fine-tuning ke baad bhi app mein original model kyun hai?

Phase 3 mein ResNet-34 ka last block bhi train kiya, colour changes add kiye aur zyada German images use ki. German validation par road-access F1 72.3% se 70.0% hua. Louisiana ke doosre group par 40.6% se 41.3% hua, par 24 extra false alarms aaye. Humne Louisiana dekhkar model switch nahi kiya. Real rescue ke liye road closures aur safe routes ground par verify karne padenge.

Evidence dekho → [Phase 3 experiment](PHASE3.md) · [Scoring code](../rescuegap/phase3_score.py)

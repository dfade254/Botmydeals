"""Builds courses/hic-100.json: the HIC 100 course (Happy Institute of Cannabis) as a Bot My Deals course bot.

Each lesson is a title and 3 to 7 short sentences. Every sentence is one point on the slide and is spoken
aloud, so: no abbreviations with full stops (e.g., U.S.), numbers written the way they are said.
Optional title prefix: [points], [cards] (2 to 4 sentences) or [statement] (first sentence large)."""
import json, pathlib, re

L = []
def lesson(title, *sentences):
    L.append({"title": title, "body": " ".join(sentences)})

# ---------- Module 1: the plant ----------
lesson("[statement] Know the plant, know the foundation",
  "The cannabis plant is more than just flower: every part plays a role in growth, potency and quality.",
  "Its life cycle runs from seed or clone, to vegetative growth, to flowering, harvest and post-harvest.",
  "Healthy plants, plus the right environment, plus time, equal quality flower.")
lesson("[cards] The parts of the plant",
  "Flowers are resin-rich reproductive structures and the main source of cannabinoids and terpenes.",
  "Trichomes are tiny glands that produce those cannabinoids and terpenes.",
  "Sugar leaves are small, trichome-covered leaves that protect the flowers.",
  "Fan leaves are large leaves that capture light for photosynthesis and power the plant.")
lesson("Cannabinoids: THCA, THC and CBD",
  "Cannabinoids interact with the body's endocannabinoid system, which influences mood, pain, appetite and more.",
  "THCA is the raw, non-intoxicating form found in the living plant.",
  "Heat converts THCA into THC, the compound responsible for intoxicating effects.",
  "CBD is non-intoxicating and is known for its potential therapeutic benefits.")
lesson("[statement] CBG, CBN and decarboxylation",
  "Decarboxylation is heat removing a carboxyl group from THCA, which turns it into THC.",
  "CBG is often called the mother cannabinoid, because other cannabinoids form from it.",
  "CBN forms as THC breaks down over time through oxidation.",
  "Lower heat, around 230 to 250 degrees Fahrenheit, preserves terpenes.",
  "More heat, around 300 to 330 degrees, speeds up the conversion.")
lesson("Terpenes: myrcene, limonene and caryophyllene",
  "Terpenes are aromatic compounds that shape the smell, flavor and experience of each strain.",
  "Myrcene smells earthy and musky and is often associated with relaxation.",
  "Limonene smells of citrus and is often associated with an elevated mood.",
  "Caryophyllene smells peppery and spicy and is often associated with calm.")
lesson("Terpenes: linalool, pinene and humulene",
  "Linalool smells floral and is often associated with calm and stress relief.",
  "Pinene smells of fresh pine and is often associated with alertness.",
  "Humulene smells woody and herbal.",
  "Terpenes don't determine medical effects on their own: they work with cannabinoids in what's called the entourage effect.",
  "Always talk about them responsibly and stay compliant.")

# ---------- Module 2: from genetics to harvest ----------
lesson("[statement] Genetics set the potential",
  "Genetics set the potential, and operations determine whether you reach it.",
  "Start with cultivar selection: what are we producing, and why?",
  "Choose for the traits you want: potency, flavor, aroma, yield, resistance and growth structure.",
  "Keep healthy, proven mother stock, so traits stay stable and results are predictable at scale.")
lesson("Why we clone",
  "Clones are exact genetic copies of the mother plant.",
  "They give uniform growth, yield and potency across the crop.",
  "They skip the seedling stage, so they establish faster.",
  "Cloning lets you keep and scale your best-performing genetics.")
lesson("[cards] Choosing a good cutting",
  "Start with a healthy, pest-free mother plant with vigorous, strong growth.",
  "Take new growth from the top or middle branches.",
  "An ideal cutting is 3 to 6 inches long, with 2 to 4 sets of leaves.",
  "It should have a firm stem and no buds or flowers.")
lesson("Cloning step by step",
  "Clean your tools with isopropyl alcohol and sanitize your workspace.",
  "Cut at a 45-degree angle just below a node, and remove the lower leaves.",
  "Trim large fan leaves, keeping the top one or two sets.",
  "Dip the cut end in rooting hormone and place it in rockwool, a coco plug or cloning gel.",
  "Keep humidity at 70 to 90 percent, temperature at 72 to 78 degrees and light low.",
  "Roots appear in 7 to 14 days; then transplant and grow on.")
lesson("From seed to late veg",
  "Germination takes about 3 days: keep seeds warm, dark and moist.",
  "In weeks 1 and 2, seedlings grow their first true leaves under gentle light, warmth and humidity.",
  "Early veg, weeks 2 to 4, brings rapid leaf and root growth.",
  "Mid veg, weeks 4 to 6, builds structure and canopy, so increase light and nutrients.",
  "Late veg is for final shaping and training before the switch to flowering.")
lesson("The vegetative environment",
  "Keep days at 72 to 82 degrees Fahrenheit and nights at 65 to 75.",
  "Run humidity at 65 to 70 percent for seedlings and 50 to 60 percent in veg.",
  "Give 18 to 24 hours of light a day, raising intensity gradually as plants grow.",
  "Keep the medium moist, not soggy, with good air circulation.",
  "Train early with topping and low-stress training, and inspect plants daily.")
lesson("[statement] Commercial cultivation",
  "Commercial cultivation means clean, potent, consistent flower at scale, grown safely and in full compliance.",
  "It rests on six elements: environment, irrigation and nutrition, lighting, airflow, plant health and crop management.",
  "Monitor EC, pH and runoff, and match light intensity and spectrum to each stage.",
  "Integrated pest management means scouting daily and dealing with problems early.")
lesson("The cultivation process",
  "Prep and set up: clean, sanitize and calibrate your equipment.",
  "In veg, build strong roots and structure.",
  "To start flowering, change the light cycle to 12 hours on and 12 hours off.",
  "In flower, support bud development and watch the environment closely.",
  "In maturation, watch the trichomes, fading leaves and terpene development, then harvest at peak potency.")
lesson("Ideal ranges in the grow room",
  "Keep daytime temperatures at 72 to 82 degrees Fahrenheit and nights at 65 to 75.",
  "Humidity runs 55 to 70 percent in veg and 40 to 50 percent in flower.",
  "Carbon dioxide runs 800 to 1,200 parts per million with enrichment, or 400 to 600 at ambient levels.",
  "Keep a constant, gentle air movement across the canopy.")
lesson("[cards] Four ways to grow",
  "Soil is traditional and forgiving: water when the top layer is dry.",
  "Coco coir is clean and fast, but needs precise feeding and balanced solution.",
  "Hydroponics gives the most control and fastest growth, but demands strict pH, EC and reservoir monitoring.",
  "Living soil builds an ecosystem: feed the soil, not the plant, and give biology time to work.")
lesson("Habits of great growers",
  "Observe plants every day, and record and track everything.",
  "Make small adjustments, not big changes.",
  "Avoid overwatering, poor drainage, wrong pH and nutrient lockout.",
  "Watch for poor airflow and too much or too little light.",
  "Never ignore early signs of pests or disease.")
lesson("When to harvest",
  "Trichomes are the best indicator of potency and effect, so check them with a jeweler's loupe.",
  "Clear trichomes mean the plant isn't ready yet.",
  "Cloudy, milky trichomes mean peak THC.",
  "Amber trichomes are commonly linked to more CBN and a more relaxing, sedative effect.",
  "Pistils help too: when most have darkened and curled in, the plant is ready.",
  "Strain type, flower development and the grow environment all affect timing.")
lesson("The harvest, step by step",
  "Prepare by cleaning your space and tools and getting the drying area ready.",
  "Some growers flush with plain water for 7 to 14 days before harvest.",
  "Cut at the base of the main stem and handle plants gently.",
  "Remove large fan leaves to improve airflow, then wet-trim or dry-trim.",
  "Hang whole branches or use drying racks, and label batches by strain and date.")

# ---------- post-harvest ----------
lesson("Drying",
  "Dry at 60 to 70 degrees Fahrenheit and 55 to 65 percent relative humidity.",
  "Use gentle, indirect airflow and darkness or very low light.",
  "Drying usually takes 7 to 14 days, depending on strain, bud size and environment.",
  "Drying too fast causes harsh smoke and terpene loss.",
  "Drying too slowly raises the risk of mold and mildew.")
lesson("[cards] Three ways to trim",
  "Hand trimming gives the best appearance and quality, but takes more time and labor.",
  "Machine trimming is faster and more consistent, with slightly lower bag appeal.",
  "Bucking removes only the large fan leaves and suits extracts or lower grades.")
lesson("Curing",
  "Cure in clean, airtight glass jars filled 75 to 80 percent full.",
  "Burp the jars once or twice a day for the first one to two weeks.",
  "Keep the humidity inside the jars at 58 to 62 percent.",
  "Cure for 2 to 8 weeks for the best results.",
  "Avoid plastic bags and storage that is hot, humid or in direct light.")
lesson("[statement] Moisture and grading",
  "Use a moisture meter: 10 to 14 percent moisture content is ideal.",
  "Above 14 percent risks mold, mildew and a poor cure.",
  "Below 10 percent means harsh smoke, terpene loss and crumbling buds.",
  "Finish with inspection and grading, then store the flower or send it on to manufacturing or packaging.")

# ---------- manufacturing, testing, packaging, transfer ----------
lesson("How manufacturing works",
  "Manufacturing turns cannabis biomass or concentrates into consistent, safe products.",
  "Quality in equals quality out, whether the input is flower, trim, concentrate or isolate.",
  "Extraction pulls out the cannabinoids and terpenes, and refinement purifies them through winterization, filtration and decarboxylation.",
  "Formulation doses them accurately, and production makes edibles, topicals, tinctures, capsules, concentrates and vapes.",
  "Packaging, labeling and quality control come last, before release.")
lesson("[cards] Four extraction methods",
  "Butane extraction is highly efficient, but needs proper equipment and safety controls.",
  "Ethanol extraction uses food-grade alcohol and suits tinctures and full-spectrum products.",
  "Rosin uses only heat and pressure, preserves terpenes well and suits small, premium batches.",
  "Ice water hash uses ice, water and agitation to separate trichomes into bubble hash.")
lesson("Good manufacturing practices",
  "Keep a clean, sanitized, organized workspace with trained, qualified staff.",
  "Write standard operating procedures, and keep batch records for traceability.",
  "Calibrate and maintain your equipment.",
  "Watch the critical control points: temperature, time and agitation, dosing accuracy, cleanliness and storage.",
  "Common mistakes include poor starting material, skipped testing and weak record keeping.")
lesson("How products are tested",
  "Every batch must meet strict standards before it can be sold.",
  "A representative sample is collected from each batch and sent to a licensed lab, with a documented chain of custody.",
  "The lab logs the sample, tests it with validated methods and reviews the data.",
  "The lab issues a certificate of analysis, or COA.",
  "A batch that passes is released for sale; one that fails is held, reworked or destroyed.")
lesson("What labs test for",
  "Potency measures THC, CBD and other cannabinoids, so labels are accurate.",
  "Microbial tests detect bacteria, yeast and mold.",
  "Residual solvent tests check for harmful leftovers from extraction.",
  "Pesticide screens check that residues are within allowed levels.",
  "Heavy metal tests look for lead, arsenic, cadmium and mercury.",
  "Mycotoxin tests detect toxins from mold, and water activity measures moisture to help prevent mold.")
lesson("Reading a COA",
  "Review every test result on the certificate.",
  "Check each result against its limit and its pass or fail status.",
  "Make sure the date and batch number match the product.",
  "Batches commonly fail for microbes, excess solvents, pesticides or heavy metals, high moisture or an unrepresentative sample.",
  "Keep every COA for your records.")
lesson("Packaging the product",
  "Packaging protects quality, keeps consumers safe and carries the information the law requires.",
  "Gather approved materials, weigh or portion accurately, and avoid overfilling.",
  "Apply the label, engage the child-resistant closure and add a tamper-evident seal where required.",
  "Scan the package into the tracking system and inspect it before storage or dispatch.",
  "Use opaque or light-resistant packaging where required, and keep packaging materials clean and dry.")
lesson("What goes on the label",
  "Labels show the licensee's name and license number, the product type and the quantity.",
  "They show total THC and THC per serving, plus CBD where applicable, and the ingredients.",
  "They carry the batch or lot number, the tracking ID, and the packaging and expiration dates.",
  "They include the universal THC symbol, the required warnings and a QR code where required.",
  "Requirements vary by state, so always follow current local rules.")
lesson("Transfers between licensees",
  "Products may only move between licensed facilities, and both sender and receiver need active licenses.",
  "Plan the transfer, prepare and label the product, and create the transfer in Metrc before anything moves.",
  "Load products into secure, locked containers with tamper-evident seals.",
  "Use licensed drivers and registered vehicles, and follow the approved route with no stops or deviations except emergencies.",
  "The receiver inspects the products, verifies the quantities and accepts the transfer in Metrc, then stores them securely.")
lesson("Chain of custody on the road",
  "Chain of custody runs from the licensed source, through secure transport, to the receiving licensee, who accepts and reconciles.",
  "Drivers carry the Metrc manifest, their license, the vehicle registration and emergency contacts.",
  "Vehicles should have a locked cargo area, GPS tracking and climate control where needed.",
  "Never transport across state lines, and never mix personal items with cannabis products.",
  "Report any loss, theft or diversion immediately.")

# ---------- Module 3: retail and regulation ----------
lesson("The retail customer journey",
  "Retail is where the cannabis journey comes full circle.",
  "Customers learn about you, arrive at a clean, welcoming store and check in with a valid ID showing they're 21 or older.",
  "Staff listen to their needs, recommend the right products and explain dosage: start low, go slow.",
  "Ring up accurately, take payment securely and thank the customer.",
  "Consistent quality and service turn first-time customers into loyal fans.")
lesson("Retail done right",
  "Verify every customer's age and keep ID logs, with no exceptions.",
  "Follow purchase and possession limits, and sell only sealed products.",
  "No consumption on the premises, unless you're a licensed lounge.",
  "Suggest products that fit the customer, don't just sell the most expensive.",
  "Protect customer privacy, keep displays correctly labeled and report discrepancies immediately.")
lesson("[statement] Three levels of regulation",
  "Cannabis businesses must comply with federal, state and local rules at the same time.",
  "Federal law covers controlled substances, taxes, banking, transport and workplace safety.",
  "The state creates cannabis laws and handles licensing, testing, tracking and oversight.",
  "Cities and counties handle zoning, land use and local permits.",
  "If any level isn't followed, a business can face fines, license suspension or closure.")
lesson("Who regulates cannabis in New Mexico",
  "The Cannabis Control Division, part of the Regulation and Licensing Department, licenses and regulates the industry and runs the seed-to-sale system.",
  "The Department of Health protects public health through testing, product safety and labeling requirements.",
  "The Taxation and Revenue Department collects gross receipts and cannabis excise taxes.",
  "The Environment Department regulates water use, waste, pesticides and environmental permits.",
  "Federally, the DEA enforces federal drug laws and the IRS enforces tax rules, including Section 280E.",
  "Fire marshals, the attorney general, local law enforcement and city planning and zoning also play a part.")
lesson("Building a culture of compliance",
  "Compliance protects your license, builds trust, reduces risk and makes operations run more smoothly.",
  "The core areas are licensing, track and trace in Metrc, SOPs, training, records, security and consumer education.",
  "Document everything: if it isn't documented, it didn't happen.",
  "Be inspection-ready every day, because regulators may visit announced or unannounced.",
  "When something goes wrong, identify the root cause, correct it and update your SOPs to prevent it.")

# ---------- Module 4: safety and sanitation ----------
lesson("Workplace safety",
  "Safety is everyone's responsibility and more important than speed or profit.",
  "Common hazards include plant allergens and mold, chemicals, slips and falls, electrical and fire risks, and repetitive strain.",
  "Control them with PPE, proper storage, clean dry floors, GFCI outlets and good lifting technique.",
  "Wear the right PPE: gloves, eye protection, respirators, non-slip closed-toe shoes and protective clothing.",
  "Never work impaired, know your exits and first aid kits, and report every hazard and near miss: no blame, just solutions.")
lesson("Sanitation",
  "Sanitation prevents contamination and protects your plants, your product and your team.",
  "Follow five principles: clean, disinfect, prevent cross-contamination, maintain and verify.",
  "Remove dirt and debris before disinfecting, use approved products and respect their contact times.",
  "Approved products include EPA-registered disinfectants, isopropyl alcohol at 70 percent or higher and food-grade sanitizers.",
  "Wash hands often, wear gloves and hairnets, change clothes between areas and keep cleaning logs up to date.")

FAQ = [
  ("What is THCA?", "THCA is the raw, non-intoxicating form of THC found in the living plant. Heat turns it into THC through decarboxylation."),
  ("What is decarboxylation?", "It's heat removing a carboxyl group from THCA, which turns it into THC. Lower heat, around 230 to 250 degrees Fahrenheit, preserves terpenes, and around 300 to 330 degrees speeds it up."),
  ("Does CBD get you high?", "No. CBD is non-intoxicating. THC is the compound responsible for intoxicating effects."),
  ("What is the entourage effect?", "It's the idea that terpenes, cannabinoids and other compounds work together to create each strain's effects, rather than any one compound on its own."),
  ("What are trichomes?", "Tiny glands on the flowers and sugar leaves that produce cannabinoids and terpenes. Checking their color is the best way to time a harvest."),
  ("How do I know when to harvest?", "Check the trichomes with a jeweler's loupe. Clear means not ready, cloudy means peak THC, and amber is commonly linked to a more relaxing effect. Most pistils should be darkened and curled in."),
  ("How long does drying take?", "Usually 7 to 14 days, at 60 to 70 degrees Fahrenheit with gentle, indirect airflow and very low light."),
  ("How long should I cure?", "Two to eight weeks in airtight glass jars filled 75 to 80 percent, burping them once or twice a day for the first one to two weeks."),
  ("What moisture content is ideal?", "Ten to 14 percent. Wetter risks mold, and drier means harsh smoke and lost terpenes."),
  ("How long do clones take to root?", "Usually 7 to 14 days, with humidity at 70 to 90 percent, temperatures of 72 to 78 degrees and low light."),
  ("What light cycle triggers flowering?", "Switching to 12 hours of light and 12 hours of darkness. In veg, plants get 18 to 24 hours of light."),
  ("What is IPM?", "Integrated pest management: scouting plants daily and dealing with pests and disease early, before they spread."),
  ("What is a COA?", "A certificate of analysis: the lab report for a batch. Check each result against its limit, its pass or fail status, and that the date and batch number match."),
  ("What do labs test for?", "Potency, microbes, residual solvents, pesticides, heavy metals, mycotoxins and water activity."),
  ("What happens if a batch fails testing?", "It's held back. Depending on the rules, it may be reworked or destroyed, but it can't be sold as it is."),
  ("What is Metrc?", "The seed-to-sale tracking system. Every plant, product and transfer is tracked in it, and transfers must be created before transport and accepted by the receiver."),
  ("Can I transport cannabis across state lines?", "No. Never transport cannabis across state lines."),
  ("What documents does a driver carry?", "The Metrc transfer manifest, their driver's license, the vehicle registration, the source and destination licenses, and emergency contact information."),
  ("What goes on a cannabis label?", "The licensee name and license number, product type and quantity, THC and CBD content, ingredients, batch and tracking IDs, packaging and expiration dates, the universal THC symbol and required warnings. Rules vary by state."),
  ("How old do customers have to be?", "Twenty-one or older, with a valid ID checked at every visit. No exceptions."),
  ("Who licenses cannabis businesses in New Mexico?", "The Cannabis Control Division, part of the Regulation and Licensing Department."),
  ("Who collects cannabis taxes in New Mexico?", "The Taxation and Revenue Department collects gross receipts and cannabis excise taxes. Federally, the IRS enforces tax law, including Section 280E."),
  ("What is Section 280E?", "A federal tax rule that limits the business deductions cannabis businesses can take. Check its current status with your tax advisor, as rules can change."),
  ("What should I do after a near miss?", "Report it. Near misses help prevent real incidents, and reporting is about solutions, not blame."),
  ("What PPE do I need?", "It depends on the task: gloves, eye protection, respirators for dust, mold or chemicals, non-slip closed-toe shoes and protective clothing. Replace worn or damaged items right away."),
  ("What strength of isopropyl alcohol should I use?", "Seventy percent or higher, following the label and safety data sheet."),
  ("What's the difference between cleaning and disinfecting?", "Cleaning removes dirt, debris and organic material. Disinfecting comes after, using approved products and following their contact times."),
]

course = {"type": "course", "bot": {
  "title": "HIC 100: Cannabis Industry Foundations",
  "tagline": "From the plant and its compounds to cultivation, manufacturing, testing, retail, regulation and safety, in short lessons you can ask questions about.",
  "cta": "Enroll in HIC 100", "name": "Daniel", "business": "Happy Institute of Cannabis", "logo": "h",
  "about": "Happy Institute of Cannabis teaches HIC 100, Cannabis Industry Foundations. The course covers the cannabis plant, cannabinoids and terpenes, genetics, cloning, cultivation, harvest and post-harvest, manufacturing, testing, packaging, transfer and distribution, retail, regulation in New Mexico, compliance, workplace safety and sanitation.",
  "offer": "To keep going and earn your HIC 100 certificate, enroll with Happy Institute of Cannabis.",
  "includes": ["The plant, cannabinoids and terpenes", "Genetics, cloning and the vegetative stage", "Commercial cultivation and harvest",
               "Drying, trimming and curing", "Manufacturing, testing and packaging", "Transfer and distribution",
               "Retail, regulation and compliance in New Mexico", "Workplace safety and sanitation"],
  "faq": [{"q": q, "a": a} for q, a in FAQ], "steps": L,
  "checkout": "", "booking": "", "guarantee": "", "testimonials": [],
  "theme": "forest", "accent": "#f26a21", "avatar": "daniel",
  "cartesia_voice": "91da735e-a937-4ac3-b8a5-e584a94ec2d3"}}   # Daniel's cloned voice (Netlify voice function)

# Checks: the page and server limits, and sentences the slide can split cleanly.
b = course["bot"]
assert len(L) <= 40 and len(b["faq"]) <= 30 and len(b["includes"]) <= 8, (len(L), len(b["faq"]))
for s in L:
    assert len(s["title"]) <= 100 and len(s["body"]) <= 1500, s["title"]
    assert not re.search(r"\b(e\.g|i\.e|U\.S|vs|etc)\.", s["body"]), s["title"]
    n = len(re.split(r"(?<=[.!?])\s+", s["body"]))
    assert 3 <= n <= 7, (s["title"], n)
    if s["title"].startswith("[cards]"): assert 2 <= n <= 4, s["title"]
for f in b["faq"]: assert len(f["q"]) <= 200 and len(f["a"]) <= 600
out = pathlib.Path(__file__).with_name("hic-100.json")
out.write_text(json.dumps(course, indent=1, ensure_ascii=False))
words = sum(len((s["title"] + " " + s["body"]).split()) for s in L)
print(f"{out.name}: {len(L)} lessons, {len(b['faq'])} FAQ, {words} words ≈ {words / 150:.0f} min spoken")

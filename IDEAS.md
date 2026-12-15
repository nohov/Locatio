# Hackathon project ideas that already won, and are unlike the rest

Generated 2026-12-15 from `data/rankings.csv.gz`. The 150 most novel winning projects, reframed as ideas and grouped into 37 themes (embedding clusters labelled by their top TF-IDF terms). Pitches are the projects' own taglines or first description sentence.

**Curated**: the top 3,369 ranked projects were classified by an LLM from their own text; 2,594 are clear software, hardware, data-science or game ideas that are not just a persona, and only those are listed. Near-identical ideas (cosine ≥ 0.80 to a higher-ranked listed one) are folded into it as “(+N similar)”. At most 3 ideas per hackathon are listed (361 further ones skipped). 2,211 distinct ideas remain.
Method, formulas and limitations: [docs/METHOD.md](docs/METHOD.md).

| Source | Winning entries | Projects | Hackathons | Ranked |
|---|---:|---:|---:|---:|
| devpost | 78,254 | 76,954 | 9,385 | 73,920 |
| spaceapps | 8,929 | 8,929 | 3,519 | 3,553 |
| ethglobal | 5,435 | 5,435 | 64 | 5,434 |
| dorahacks | 2,530 | 2,480 | 236 | 2,379 |
| congressional | 2,312 | 2,312 | 2,305 | 1,740 |
| akindo | 1,537 | 1,444 | 64 | 1,395 |
| hackaday | 1,132 | 1,117 | 55 | 1,110 |
| taikai | 859 | 859 | 182 | 637 |
| colosseum | 716 | 716 | 12 | 329 |
| devto | 617 | 617 | 92 | 616 |
| hackerearth | 501 | 501 | 80 | 440 |
| cerebralvalley | 417 | 417 | 71 | 376 |
| lablab | 411 | 411 | 109 | 393 |
| imaginecup | 336 | 334 | 13 | 297 |
| metagame | 301 | 301 | 122 | 52 |
| hashnode | 269 | 269 | 24 | 190 |
| aitinkerers | 218 | 218 | 50 | 200 |
| junction | 182 | 182 | 5 | 17 |
| hackquest | 165 | 165 | 20 | 160 |
| ludumdare | 134 | 134 | 44 | 124 |
| hfspaces | 91 | 91 | 6 | 85 |
| msagents | 16 | 16 | 1 | 16 |
| **total** | **105,362** | **103,902** | **16,459** | **93,463** |

*Ranked* excludes projects whose text is too short to judge (< 40 words) or that have too few cross-hackathon neighbours; they remain in the CSV with a `flag`.

## Themes

- [language, languages, english, translation](#theme-10) (1)
- [que, para, una, los](#theme-0) (9)
- [arduino, music, control, keyboard](#theme-15) (26)
- [sensor, device, arduino, phone](#theme-27) (10)
- [agent, code, agents, data](#theme-20) (3)
- [code, website, web, html](#theme-55) (3)
- [community, volunteer, volunteers, website](#theme-58) (3)
- [mental, health, mood, daily](#theme-50) (2)
- [energy, solar, power, water](#theme-46) (10)
- [robot, arduino, control, hardware](#theme-38) (10)
- [emergency, safety, location, safe](#theme-57) (4)
- [text, notes, reading, students](#theme-35) (4)
- [students, campus, college, student](#theme-54) (1)
- [financial, money, data, spending](#theme-18) (10)
- [image, images, art, model](#theme-23) (7)
- [game, players, player, games](#theme-42) (4)
- [data, disaster, weather, water](#theme-21) (4)
- [game, games, fun, play](#theme-56) (3)
- [social, media, content, website](#theme-53) (7)
- [website, code, web, css](#theme-29) (3)
- [blockchain, contract, decentralized, smart](#theme-28) (3)
- [data, model, learning, machine](#theme-37) (1)
- [car, parking, traffic, driving](#theme-2) (2)
- [music, song, songs, spotify](#theme-34) (2)
- [voting, political, vote, election](#theme-31) (3)
- [farmers, crop, plant, plants](#theme-32) (1)
- [detection, fake, data, suspicious](#theme-36) (2)
- [unity, virtual, reality, oculus](#theme-51) (1)
- [map, location, maps, google](#theme-48) (1)
- [game, earth, environment, environmental](#theme-9) (1)
- [food, waste, grocery, restaurants](#theme-22) (1)
- [medical, patients, patient, healthcare](#theme-4) (2)
- [voice, speech, audio, text](#theme-52) (1)
- [travel, trip, flight, destination](#theme-43) (2)
- [nft, blockchain, nfts, wallet](#theme-59) (1)
- [wallet, secure, private, contract](#theme-26) (1)
- [job, career, resume, skills](#theme-40) (1)

<a id="theme-10"></a>
## language, languages, english, translation

### Braşov or Brașov? Give 43 LLMs the wrong letter, and a third of their answers keep it
Typed with the old cedilla letters, 43 LLMs kept them in a third of their answers, even in words they chose themselves. A Kaggle benchmark with 13 tasks and no LLM judge.

Proven at Kaggle Benchmarking Challenge (Winner) · novelty +0.168 adj / 0.366 raw (#1) · [project page](https://dev.to/danielbutnar/brasov-or-brasov-15-llms-spell-my-city-right-until-you-spell-it-wrong-first-75a)

<a id="theme-0"></a>
## que, para, una, los

### Lupita says 1959. Tío Chucho says 1961. The ofrenda keeps both.
Every family has the argument.

Proven at Hacktoberfest Open-Source AI Challenge Week 4: Ghost in the Machine (Best Use of Tiger Data) · novelty +0.145 adj / 0.345 raw (#5) · [project page](https://dev.to/ritesist/lupita-says-1959-tio-chucho-says-1961-the-ofrenda-keeps-both-15gh)

### Qafal
Qatar then and now: photo compare, chat and original pages

Proven at Qai x Hugging Face Hackathon (Top 3 winner; Finalist (top 15)) · novelty +0.127 adj / 0.319 raw (#17) · [project page](https://huggingface.co/spaces/yaser-aj/qafal)

### Every rhyme rule I gave Gemma, it found a loophole. Catrina News turns today's tech headlines into Día de los Muertos calaveras
Gemma 3 writes satirical Día de los Muertos calaveras about today's tech news on a laptop, plain Python checks every Spanish rhyme, and ElevenLabs gives La Catrina her voice.

Proven at Hacktoberfest Open-Source AI Challenge Week 4: Ghost in the Machine (Best Use of ElevenLabs) · novelty +0.114 adj / 0.314 raw (#52) · [project page](https://dev.to/finallyjay/every-rhyme-rule-i-gave-gemma-it-found-a-loophole-catrina-news-turns-todays-tech-headlines-into-1efb)

### Tayseer — Government Services Copilot
Tayseer (تيسير) — Qatar Government Services Copilot Formerly QatarOne.

Proven at Qai x Hugging Face Hackathon (Finalist (top 15)) · novelty +0.107 adj / 0.307 raw (#101) · [project page](https://huggingface.co/spaces/ashqa/team-QH-200-Tayseer-app)

### KinoMann
KinoMann is the only thing that you need to be fully informed for the current cinema trends.

Proven at Samsung Smart TV Challenge (Germany Popular Choice Awards) · novelty +0.106 adj / 0.337 raw (#107) · [project page](https://devpost.com/software/kinomann)

### TaaS - Trailer as a Service
Automatisierte & intelligente Custerlogistik inklusive Monitoring

Proven at Hypermotion Smart Mobility & Smart Logistics Hackathon (3. Preis) · novelty +0.105 adj / 0.298 raw (#112) · [project page](https://devpost.com/software/taas)

### Exorcista
Exorcista za necelých 300

Proven at IoT and GameDev KPI Courses Hackathon (Best GameDev Project) · novelty +0.099 adj / 0.299 raw (#185) · [project page](https://devpost.com/software/koniferum)

### Bluethalyzer
Un alcoholímetro que evita el exceso

Proven at WeCanCode Global Hackathon Mexico 2016 (1st Prize Winners) · novelty +0.097 adj / 0.299 raw (#215) · [project page](https://devpost.com/software/bluethalyzer)

### BalticTherm - Rezirkuläres Dämmmaterial aus Seegras
Das angestrebte Ziel ist es, einen Dämmstoff aus heimischem Seegras als nachhaltigeund zirkulär nutzbare Alternative zu konventionellen Dämmstoffen zu etablieren und diesezu ersetzen.

Proven at Ocean Re-CREATION Challenge 2021 (ORCC Booster program) · novelty +0.097 adj / 0.293 raw (#222) · [project page](https://devpost.com/software/baltictherm-rezirkulares-dammmaterial-aus-seegras)

<a id="theme-15"></a>
## arduino, music, control, keyboard

### Hacking a iMac G5 into an HDMI monitor
Resto-modding an old 20" iMac G5 iSight so the LCD can work as an external HDMI monitor for a laptop.

Proven at Making Tech At Home (Top 30 Grab Bag Winner; Runner-up) · novelty +0.130 adj / 0.327 raw (#14) · [project page](https://hackaday.io/project/171624-hacking-a-imac-g5-into-an-hdmi-monitor)

### VAIO Palmtop PC mSATA SSD upgrade
In the quest for upgrades and 'future proofing' I will attempt to squish an mSATA SSD into a Vaio palmtop where nature never intended.

Proven at Flexible PCB Concept Contest (Free Flexible PCB Winner) · novelty +0.128 adj / 0.328 raw (#15) · [project page](https://hackaday.io/project/165134-vaio-palmtop-pc-msata-ssd-upgrade)

### Meatloaf
The internet is a massive floppy drive for your C64 with Meatloaf!

Proven at Retrocomputing Contest (Honorable Mention) · novelty +0.122 adj / 0.319 raw (#28) · [project page](https://hackaday.io/project/180051-meatloaf)

### NEDONAND homebrew computer
NEDONAND is 8-bit homebrew computer entirely built out of many 74F00 chips (2-input NAND gates)

Proven at The 2016 Hackaday Prize (Finalist: Design Your Concept) · novelty +0.121 adj / 0.322 raw (#30) · [project page](https://hackaday.io/project/9795-nedonand-homebrew-computer)

### Menorah555
Menorah with LED "candles" that are lit using a shamash (helper candle)

Proven at 555 Timer Contest (Winner) · novelty +0.120 adj / 0.318 raw (#33) · [project page](https://hackaday.io/project/182920-menorah555)

### PERSEUS-9 homemade mobile 6502 computer
PERSEUS-9 is a die-cast aluminum housing mobile computer having dual 6502 CPU, 48 keys and 40 x 7 LED character display.

Proven at 2022 Cyberdeck Contest (Honorable Mention) · novelty +0.118 adj / 0.310 raw (#37) · [project page](https://hackaday.io/project/186479-perseus-9-homemade-mobile-6502-computer)

### Laser VZ-200 Lazarus Daughter Board
Resurrect your dead VZ-200 with this board - and add 32 KBs of RAM as well!

Proven at Retrocomputing Contest (Honorable Mention) · novelty +0.112 adj / 0.312 raw (#61) · [project page](https://hackaday.io/project/204602-laser-vz-200-lazarus-daughter-board)

### K40 Limit switch replacement
Replace K40's mechanical or broken limit switches with a flexi PCB

Proven at Flexible PCB Concept Contest (Free Flexible PCB Winner) · novelty +0.112 adj / 0.311 raw (#65) · [project page](https://hackaday.io/project/165545-k40-limit-switch-replacement)

### Toshiba T3200SXC fix/upgrade: new PSU, LCD, WiFi
Restoration of 31-year old first* portable with color TFT screen. Re-designed PSU, adaptor for new LCD, WiFi with untouched chassis

Proven at Supplyframe DesignLab: 2022 Hackaday Prize (Finalist: Hack it Back; Challenge 3: Hack it Back) · novelty +0.111 adj / 0.303 raw (#75) · [project page](https://hackaday.io/project/186447-toshiba-t3200sxc-fixupgrade-new-psu-lcd-wifi)

### EBTKS - HP85A/B Tape Drive Replacement
Bringing HP Series80 computers (HP85A/B et al) back to life and a great upgrade

Proven at Reinvented Retro Contest (Winner) · novelty +0.110 adj / 0.310 raw (#77) · [project page](https://hackaday.io/project/180400-ebtks-hp85ab-tape-drive-replacement)

### Ternary abuse of CMOS logic
Using standard 4000 series ICs to build ternary circuits

Proven at Component Abuse Challenge (Honorable Mention) · novelty +0.109 adj / 0.311 raw (#87) · [project page](https://hackaday.io/project/204131-ternary-abuse-of-cmos-logic)

### ULX3S powerful ECP5 board for open source FPGA
University digital Logic Learning Xtensible board release 3 with SDRAM

Proven at Supplyframe DesignLab: 2019 Hackaday Prize (Bootstrap Winner) · novelty +0.108 adj / 0.306 raw (#90) · [project page](https://hackaday.io/project/159108-ulx3s-powerful-ecp5-board-for-open-source-fpga)

### Pavapro - portable AVR programmer
Pavapro is tiny programmer you can bring anywhere. You can load binary file into it and bring/use it as you wish. And a bit more than that.

Proven at Trinket Everyday Carry Contest (2nd Place) · novelty +0.107 adj / 0.306 raw (#97) · [project page](https://hackaday.io/project/3511-pavapro-portable-avr-programmer)

### pico-mac-nano
Miniature, functioning Macintosh 128k running on an RP Pico

Proven at Retrocomputing Contest (Honorable Mention) · novelty +0.106 adj / 0.303 raw (#111) · [project page](https://hackaday.io/project/203187-pico-mac-nano)

### Trigger Keys for MSX Computer
3D printed replacement keys for a CASIO PV-16 MSX computer

Proven at Repairs You Can Print Contest (20 Winners of $100 Tindie Credit) · novelty +0.105 adj / 0.305 raw (#114) · [project page](https://hackaday.io/project/44344-trigger-keys-for-msx-computer)

### Billy the Bar Bass
Billy the Bar Bass is greeting you and giving you advice what to drink in a bar

Proven at hackaTUM 2017 (Iteratec) · novelty +0.103 adj / 0.334 raw (#132) · [project page](https://devpost.com/software/billy-the-bar-bass)

### RS232 to TTL/I2C FeatherWing
This FeatherWing board converts RS232 to TTL and then to I2C, and vice versa. Includes RTS and CTS in case needed.

Proven at Take Flight with Feather (Winner) · novelty +0.103 adj / 0.302 raw (#133) · [project page](https://hackaday.io/project/169161-rs232-to-ttli2c-featherwing)

### DIY Lithophane Floating Lamp
A Lithophane Floating Lamp for your loved ones.

Proven at Making Tech At Home (Top 30 Grab Bag Winner; Runner-up) · novelty +0.103 adj / 0.338 raw (#136) · [project page](https://hackaday.io/project/172152-diy-lithophane-floating-lamp)

### Adjustable Voltage Reference with OPAMP 741
Adjustable voltage reference circuit with 0-9.99 V output. Output voltage is set with 3 digit pushwheel switch

Proven at Op Amp Challenge (Honorable Mention) · novelty +0.102 adj / 0.298 raw (#148) · [project page](https://hackaday.io/project/190557-adjustable-voltage-reference-with-opamp-741)

### WDC-1 a "Working Digital Computer"
Make a computer based on the book "How to Build a Working Digital Computer" by Edward Alcosser, James P. Phillips, and Allen M. Wolk

Proven at Reinvented Retro Contest (Honorable Mention) · novelty +0.102 adj / 0.302 raw (#156) · [project page](https://hackaday.io/project/168833-wdc-1-a-working-digital-computer)

### Sentez!
Sentez! Let the wine do the talking… we handle the swirling Drop the glass, press Start: Sentez! tunes the swirl to the sweet spot where fluid mechanics boosts aroma + taste, ideal for wine amateurs

Proven at MakeMIT x Harvard 2026 (Infosys Overall Grand Prize) · novelty +0.100 adj / 0.298 raw (#178) · [project page](https://devpost.com/software/sentez)

### RISC-iest Tape Computer
General purpose computer using Tape as system memory and an ATMega as a head (only using its processing capabilities and registers, no SRAM used). Fully Implemented in AVR assembly.

Proven at Bath Hack 2023 (XMOS - Embedded Systems, £100 Amazon Gift Card (x4)) · novelty +0.099 adj / 0.293 raw (#183) · [project page](https://devpost.com/software/risc-iest-tape-computer)

### Video Home Storage
Hacker grade magnetic tape backup

Proven at VolHacks (Watch Dogs® 2 Best Device Privacy Hack) · novelty +0.098 adj / 0.300 raw (#200) · [project page](https://devpost.com/software/video-home-storage-odumbn)

### Fire Breathing Dragon Head
Animatronic Dragon Head that Breathes Real Fire

Proven at 2023 Halloween Contest on Hackaday (2nd Place) · novelty +0.098 adj / 0.299 raw (#201) · [project page](https://hackaday.io/project/193419-fire-breathing-dragon-head)

### 555 based serial ADC
Look ma! no computer! How about a 555 ADC* that outputs 230kbaud serial ascii !!

Proven at 555 Timer Contest (Shouldn’t Have Used a 555) · novelty +0.096 adj / 0.298 raw (#226) · [project page](https://hackaday.io/project/183026-555-based-serial-adc)

### Bendulum Clock
A new kind of electromechanical clock

Proven at Tell Time Contest (Runner-up) · novelty +0.096 adj / 0.295 raw (#231) · [project page](https://hackaday.io/project/185-bendulum-clock)

<a id="theme-27"></a>
## sensor, device, arduino, phone

### Olympus 12mm f2.0 Lens Mount Repair
My trusty 12mm micro 4/3 lens met it's demise after a brief cleaning: The mount ribbon cable tore. Time for a KiCad flex PCB design!

Proven at Flexible PCB Concept Contest (Free Flexible PCB Winner) · novelty +0.126 adj / 0.325 raw (#18) · [project page](https://hackaday.io/project/165825-olympus-12mm-f20-lens-mount-repair)

### RMLC Visor
A medical visor design which seeks a good compromise between lowest cost, easiest manufacture, wearer comfort and compact shipping volume.

Proven at The European Commission's EUvsVirus Hackathon, CovLab Global (Challenge Winner @ The European Commission's EUvsVirus Hackathon; Top 10 @ CovLab Global) · novelty +0.124 adj / 0.322 raw (#22) · [project page](https://devpost.com/software/rmlc-visor)

### Nexus 7 2013 Sim Card Tray
A (non-accurate) replacement Micro SIM card tray for the N7 2013

Proven at Repairs You Can Print Contest (20 Winners of $100 Tindie Credit) · novelty +0.110 adj / 0.305 raw (#80) · [project page](https://hackaday.io/project/41271-nexus-7-2013-sim-card-tray)

### Chiming Clock
Clock that chimes on the hours, halves, quarters

Proven at Tell Time Contest (Runner-up) · novelty +0.106 adj / 0.308 raw (#102) · [project page](https://hackaday.io/project/169286-chiming-clock)

### Shaving Razor - Vintage Looks With Tomorrow's Smarts
A razor with a vintage craftsman look, and tomorrow’s smarts such as Bluetooth for personalized recommendations

Proven at IoT Hack Day 2016 (Category Prize) · novelty +0.106 adj / 0.307 raw (#110) · [project page](https://devpost.com/software/shaving-razor-vintage-look-tomorrow-s-smarts)

### Precise Time Ref via 1 Pulse-Per-Second GPS Signal
OCXO (and VCXO) sensitivity is never well defined in industry, which is what I've attempted to do here.

Proven at One Hertz Challenge (Honorable Mention) · novelty +0.101 adj / 0.293 raw (#159) · [project page](https://hackaday.io/project/223-precise-time-ref-via-1-pulse-per-second-gps-signal)

### IKEA LACK Table Lamp Clock
A ceiling-mounted ikea table, with dimmable LEDs and a bunch of small lamp shades to show time.

Proven at Tell Time Contest (Runner-up) · novelty +0.101 adj / 0.315 raw (#163) · [project page](https://hackaday.io/project/169494-ikea-lack-table-lamp-clock)

### ultra low cost pH amplifier circuit for 3.3V MCU's
Ultra low cost amplifier circuit for pH sensor and 3.3V Microcontrollers

Proven at Op Amp Challenge (Honorable Mention) · novelty +0.100 adj / 0.297 raw (#175) · [project page](https://hackaday.io/project/190856-ultra-low-cost-ph-amplifier-circuit-for-33v-mcus)

### SAO Digital Multimeter
A small digital multimeter specifically for measuring SAO related stuff

Proven at Supercon 8 - Add On Contest, 2025 Pet Hacks Challenge (Best Overall @ Supercon 8 - Add On Contest; Winner @ 2025 Pet Hacks Challenge) · novelty +0.096 adj / 0.297 raw (#228) · [project page](https://hackaday.io/project/198892-sao-digital-multimeter)

### uli
Uli is a sleek, premium, and intentionally designed nicotine pouch case. Coming at only 0.39 inches thick, Uli takes up 1/3 of the space a traditional puck would.

Proven at SEP X Microsoft for Startups Hackathon (Best solution to a problem nobody asked for) · novelty +0.096 adj / 0.297 raw (#237) · [project page](https://devpost.com/software/uli)

<a id="theme-20"></a>
## agent, code, agents, data

### Delete Pega Application Wizard
Delete Pega Application Wizard is used to automate any Pega application deletion.

Proven at Pega Community Hackathon 2022 (Community Choice award) · novelty +0.125 adj / 0.325 raw (#19) · [project page](https://devpost.com/software/delete-pega-application-wizard-v80c15)

### Splunk App for Microsoft System Center Configuration Manager (SCCM) (+1 similar)
Get a bird's eye view of your Microsoft SCCM Deployment with Splunk

Proven at Splunk>Apptitude App Challenge (Microsoft SCCM - Second Place) · novelty +0.105 adj / 0.303 raw (#118) · [project page](https://devpost.com/software/splunk-app-for-microsoft-system-center-configuration-manager-sccm)

### SysAdmin
A project made using fastapi to access your machine remotely through REST APIs and get system info and save files, run scripts and schedule them to get automated emails about your machine.

Proven at The Postman API Hack (Blastoff Prize (all participants with an eligible submission)) · novelty +0.102 adj / 0.304 raw (#144) · [project page](https://devpost.com/software/sysadmin)

<a id="theme-55"></a>
## code, website, web, html

### Apache Mesos
Closed some issues in Apache Mesos open source project

Proven at HackIllinois 2018 (HackIllinois Overall Winners) · novelty +0.124 adj / 0.319 raw (#21) · [project page](https://devpost.com/software/apache-mesos)

### EZNIC
The current way to change NIC settings is inconvenient. We have created a single executable to solve this problem.

Proven at HackGSU - Spring 2018 (Diversified “NIC of Time” Challenge) · novelty +0.110 adj / 0.311 raw (#79) · [project page](https://devpost.com/software/eznic)

### Golbd Tests Improvements
Fix the failing test and increase test coverage by adding a lightweight local DNS server written in Go that can respond to simple DNS queries.

Proven at Go Hack (Best CERN Collaboration: Golbd Project) · novelty +0.106 adj / 0.307 raw (#109) · [project page](https://devpost.com/software/golbd-tests-improvements)

<a id="theme-58"></a>
## community, volunteer, volunteers, website

### Alia
Places to stay for missionaries

Proven at Code for the Kingdom Chicago 2017 (New project prize) · novelty +0.123 adj / 0.324 raw (#23) · [project page](https://devpost.com/software/alia)

### My Legal Needs
My Legal Needs is a web-based needs assessment app that helps LGBT and non-binary persons identify their medical-legal needs and that increases a local nonprofit's capacity to address those needs.

Proven at LSAC's Justice Innovation Challenge (2nd Place) · novelty +0.111 adj / 0.303 raw (#69) · [project page](https://devpost.com/software/my-legal-needs-he59pl)

### Drop Earrings Not Bombs
A ecommerce site for a project that raises funds and empowers Syrian refugees living in Istanbul, Turkey.

Proven at HackIllinois 2017 (Feed, Clothe, and Shelter) · novelty +0.097 adj / 0.294 raw (#212) · [project page](https://devpost.com/software/drop-earrings-not-bombs)

<a id="theme-50"></a>
## mental, health, mood, daily

### The Regina
A girl is a queen when she is mentally strong, physically strong and sometimes when she gets demotivated, she knows how to get back up. This web application helps you become a queen. Keep slaying!

Proven at Hack Girl Summer 2.0 (Best Gender Equality Hack) · novelty +0.118 adj / 0.318 raw (#36) · [project page](https://devpost.com/software/the-regina)

### ArGla
ArGla, Short for Arbejdsglaede, is a Danish word meaning literally 'Happiness in the workplace'.

Proven at Hack UCSC 2016 (Warriors Ticket) · novelty +0.096 adj / 0.294 raw (#235) · [project page](https://devpost.com/software/argla)

<a id="theme-46"></a>
## energy, solar, power, water

### Revoice Parts Locator
Locate and buy auto parts using your voice!

Proven at Hack Your Office (Third Place) · novelty +0.117 adj / 0.312 raw (#41) · [project page](https://devpost.com/software/revoice-parts-locator)

### Fluid Displacement Thermal Actuators
Actuators that use a hydraulic medium to transfer material phase displacement as a thermally reactive mechanical force

Proven at The 2018 Hackaday Prize (Finalist: Power Harvesting) · novelty +0.114 adj / 0.318 raw (#56) · [project page](https://hackaday.io/project/159753-fluid-displacement-thermal-actuators)

### Federator of Federators
Two DataCenters separated with two Federated Foglights Installations (10 Federated Child) unified in one Foglight

Proven at Foglight Hackathon (Innovation No-monetary Award) · novelty +0.113 adj / 0.323 raw (#58) · [project page](https://devpost.com/software/federator-of-federators)

### B.B.L.EM.P
Easily deployed, bio-fueled small blimps that provide cellular and WiFi hotspots across disaster areas with no power

Proven at SkyHack 2017 (2. Harassing Harvey, Irritating Irma, & Mocking Maria) · novelty +0.100 adj / 0.292 raw (#174) · [project page](https://devpost.com/software/b-b-l-em-p)

### Optical Power Meter (with SFP and DDM protocol)
DIY Optical Power Meter with SFP (Small Form-factor Pluggable transceiver) and DDM (Digital diagnostics monitoring ) protocol

Proven at The 2017 Hackaday Prize (Finalist: Anything Goes) · novelty +0.099 adj / 0.299 raw (#184) · [project page](https://hackaday.io/project/21599-optical-power-meter-with-sfp-and-ddm-protocol)

### Leavening Cell
leavening cell at controlled and timed temperature

Proven at Supplyframe DesignLab: 2019 Hackaday Prize (Bootstrap Winner) · novelty +0.099 adj / 0.301 raw (#187) · [project page](https://hackaday.io/project/164233-leavening-cell)

### Portal Point Generator
An efficient and compact generator that can be coupled with wind turbines or water wheels to produce upwards of 100W

Proven at The 2018 Hackaday Prize (Finalist: Power Harvesting) · novelty +0.099 adj / 0.300 raw (#192) · [project page](https://hackaday.io/project/159568-portal-point-generator)

### Semiconductors @ Home
Building all the tools neccesary to make chips at home.

Proven at The 2018 Hackaday Prize (Finalist: Open Hardware Design) · novelty +0.098 adj / 0.296 raw (#207) · [project page](https://hackaday.io/project/107598-semiconductors-home)

### The Nivalis Cooler
Keeping it cool and saving lives!

Proven at Inventathon@HCC - Space (1st Place) · novelty +0.097 adj / 0.302 raw (#216) · [project page](https://devpost.com/software/the-nivalis-cooler)

### Coin Cell Train (+3 similar)
Using a CR2477 coin cell and two 350 farad capacitors, I manage to get a loaded Lionel train to make one circuit around the Christmas tree.

Proven at Coin Cell Challenge (21 Winners of $100 Tindie Credit) · novelty +0.096 adj / 0.298 raw (#232) · [project page](https://hackaday.io/project/28470-coin-cell-train)

<a id="theme-38"></a>
## robot, arduino, control, hardware

### TOP_LAP
Mad Max Battery-Powered Portable Computer

Proven at Cyberdeck 2023 (3rd Place) · novelty +0.116 adj / 0.315 raw (#42) · [project page](https://hackaday.io/project/192217-toplap)

### TRADIS \| Fly Around
See the Diversify culture around the world

Proven at Hack Around The World (Best Domain Name from GoDaddy Registry [APAC Only]) · novelty +0.111 adj / 0.334 raw (#72) · [project page](https://devpost.com/software/tradis-fly-around)

### EVPR: Electric Variable Pitch Rotor
An electrically actuated variable pitch rotor with a wireless interface

Proven at The 2017 Hackaday Prize (Finalist: Design Your Concept; Finalist: Wheels, Wings, and Walkers) · novelty +0.108 adj / 0.306 raw (#95) · [project page](https://hackaday.io/project/20473-evpr-electric-variable-pitch-rotor)

### EATO - Electrically Assisted Take-Off
Around 10% of a given flight's total fuel load is burned in the takeoff and climbing at the start of a flight, by using a reusable electric booster we could reduce that amount by maybe 5% or more.

Proven at SkyHack 2023 (Sustainable Aviation 2nd Place) · novelty +0.107 adj / 0.304 raw (#98) · [project page](https://devpost.com/software/eato-electrically-assisted-take-off)

### DOS on Dog Sleds
Bringing the internet to a 1983 computer

Proven at VolHacks IV (Best Solo Hack) · novelty +0.105 adj / 0.305 raw (#116) · [project page](https://devpost.com/software/dos-on-dog-sleds)

### DIY Spin Coater
A spin coater is used to spread a thin layer of liquid on a flat surface to a very precise thickness, like photoresist on a PCB.

Proven at Supplyframe DesignLab: 2023 Hackaday Prize (Finalist: Gearing Up; Challenge 4: Gearing Up) · novelty +0.105 adj / 0.303 raw (#119) · [project page](https://hackaday.io/project/192036-diy-spin-coater)

### Ma'Tok staff weapon from Stargate
A staff weapon made from wood with actions, lights and projectiles

Proven at Hackaday's 2017 Sci-Fi Contest (3rd Place) · novelty +0.104 adj / 0.304 raw (#125) · [project page](https://hackaday.io/project/19722-matok-staff-weapon-from-stargate)

### CANcrusher Car Hack / Development Platform
CANcrusher is an Open Source CANbus development system for hackers and developers interested in a low-cost alternative to the $$$$ systems.

Proven at 2015 Hackaday Prize (Semifinalist) · novelty +0.101 adj / 0.298 raw (#161) · [project page](https://hackaday.io/project/7181-cancrusher-car-hack-development-platform)

### Low Cost Universal Tensile Testing Machine
An extremely low cost universal tensile testing machine made from 3D printed and commercial materials

Proven at Supplyframe DesignLab: 2023 Hackaday Prize (Finalist: Gearing Up; Challenge 4: Gearing Up) · novelty +0.099 adj / 0.297 raw (#188) · [project page](https://hackaday.io/project/192166-low-cost-universal-tensile-testing-machine)

### QNX-RasPi-Setup-Util
Configuring your QNX Raspberry Pi can be a long and boring process. Accelerate it with QNX-RasPi-Setup-Util, do all the essential steps through an interactive program in the simple way!

Proven at Hack the North 2025 (QNX: Best Use of QNX: Hardware and Software Prizes) · novelty +0.098 adj / 0.295 raw (#199) · [project page](https://devpost.com/software/qnx-raspi-setup-util)

<a id="theme-57"></a>
## emergency, safety, location, safe

### Till death do us guilty
A immersive play performed by members of the audience while receiving instructions via SMS and telephone calls.

Proven at Anvil Hack 2017 (Twilio) · novelty +0.116 adj / 0.334 raw (#43) · [project page](https://devpost.com/software/till-death-do-us-guilty)

### GetCustomFailureMessage
UserDefined failure messages for Exceptions

Proven at Power Up Automation (Snippet - 2nd Place) · novelty +0.106 adj / 0.305 raw (#106) · [project page](https://devpost.com/software/getcustomfailuremessage-reusable-uipath-workflow)

### dvServe
Crowdsource the process serving of orders of protection

Proven at Tech for Justice Hackathon+ ABA TECHSHOW (Second Place) · novelty +0.097 adj / 0.296 raw (#210) · [project page](https://devpost.com/software/dvprocessing)

### HalfTime
Reads a jail's court papers in Hindi or English, finds every undertrial who has already served the share the law sets, proves each fact from the record, and drafts the release application.

Proven at IceHacks (1st Place Overall) · novelty +0.096 adj / 0.293 raw (#233) · [project page](https://devpost.com/software/halftime-p7kv1r)

<a id="theme-35"></a>
## text, notes, reading, students

### Top American Authors in 19-21st Century Literary Anthologies
This project explores author prominence across centuries by analyzing page count and number of occurrences in American Literary Anthologies.

Proven at Data Visualization Contest - University of Texas at Arlington Libraries (30-minute massage ar the MAC; UTA Libraries Sweatshirt) · novelty +0.116 adj / 0.323 raw (#44) · [project page](https://devpost.com/software/top-30-american-authors-in-19th-21st-century-anthologies)

### Quine Apple: Bad Apple in a C Quine
A C program that prints a program and a Bad Apple frame; that program then prints a program and another Bad Apple frame; and so on... Bad Apple in a mildly novel medium.

Proven at Catapult Hacks 2025 (Funniest or Most Entertaining Project - Massage Gun, per team member) · novelty +0.107 adj / 0.300 raw (#96) · [project page](https://devpost.com/software/quine-apple-bad-apple-in-a-c-quine)

### DoesItZipf
Copy and Paste your text to see if it follows Zipf's Law

Proven at LateNightHacks (Best Educational Hack) · novelty +0.105 adj / 0.333 raw (#115) · [project page](https://devpost.com/software/doesitzipf)

### Crochet Tension Tool
A crochet aid that is attached to the hand and provides consistent tension.

Proven at The CAD Challenge 2026 (General Award) · novelty +0.105 adj / 0.343 raw (#122) · [project page](https://devpost.com/software/crochet-tension-tool)

<a id="theme-54"></a>
## students, campus, college, student

### Vision 2030
As the President of William & Mary, you must leverage your power, wealth, and popularity to put the entire campus under construction in just five years.

Proven at TribeHacks IX (Spring 2024) (Best UI/UX) · novelty +0.115 adj / 0.316 raw (#50) · [project page](https://devpost.com/software/vision-2030)

<a id="theme-18"></a>
## financial, money, data, spending

### KnoxUp
KnoxUp is an archive of projects related to the Pilot program. There are three different ways to view the data on each project. You can choose between list, timeline and map view.

Proven at Knoxville City Hackthon 2020 (Data Challenge: City of Knoxville; Fans Favorite; 1st Place) · novelty +0.114 adj / 0.326 raw (#51) · [project page](https://devpost.com/software/knoxup)

### DEWA
Experience bill payment for utility services with the Internet of Things by using DEWA Smart Samsung Galaxy Gear App

Proven at Samsung Gear App Challenge (Round 1: Finalist Prize) · novelty +0.113 adj / 0.325 raw (#59) · [project page](https://devpost.com/software/dewa)

### Postman OneDrive API Integration
API collection to perform OneDrive Operations

Proven at The Postman API Hack (Blastoff Prize (all participants with an eligible submission)) · novelty +0.108 adj / 0.307 raw (#91) · [project page](https://devpost.com/software/postman-api-p1)

### Amarizoft
Flint is meant to be a plugin for SlipMaker, which is my app that lets small ecommerce sellers customize their packing slips and standardize them across platforms.

Proven at Muse Ember Hackathon (Scale the Real World) · novelty +0.108 adj / 0.306 raw (#94) · [project page](https://cerebralvalley.ai/e/muse-ember-hackathon/hackathon/gallery/85)

### Apna Store
We created an App Store where you can download Apps

Proven at Hack IT Sapiens 2.0 (Best Beginners' Team) · novelty +0.104 adj / 0.331 raw (#129) · [project page](https://dorahacks.io/buidl/10941)

### SearsCares
Appliance Protection Plans from Sears

Proven at SEARS Retail Hackathon (Runner-up Prize) · novelty +0.101 adj / 0.303 raw (#162) · [project page](https://devpost.com/software/searscares)

### Customer Web Service Check
Verify a Web Service in real time, get the output and compare with a list of permitted values to check it is working

Proven at Foglight Hackathon (Innovation No-monetary Award) · novelty +0.100 adj / 0.321 raw (#171) · [project page](https://devpost.com/software/customer-web-service-check)

### PhoneDirectory
Can add or modify the contact list according to the user.

Proven at Funathon (Participation Prize) · novelty +0.100 adj / 0.326 raw (#172) · [project page](https://devpost.com/software/phonebook-bufict)

### Richie's Schedule
The Project Shows the daily life of the rich boy Richie , the app helps him go through what his morning routine is up to when he receives his daily work from Mr.

Proven at Bob's Build-A-Thon (Special prize for top 1st year participating team.) · novelty +0.097 adj / 0.313 raw (#224) · [project page](https://www.hackerearth.com/challenges/hackathon/bobs-build-a-thon/dashboard/f41fb92/submission/)

### Foglight Customized ChargeBack for Business Services
Customer defined chargeback mechanism to calculate the cost of a production system using predefined costs

Proven at Foglight Hackathon (Innovation No-monetary Award) · novelty +0.096 adj / 0.293 raw (#230) · [project page](https://devpost.com/software/foglight-customized-chargeback)

<a id="theme-23"></a>
## image, images, art, model

### Rössler Attractor
The Rössler attractor is the attractor for the Rössler system, a system of three non-linear ordinary differential equations originally studied by the German biochemist Otto Eberhard Rössler

Proven at McGill Physics Hackathon 2020 (Physics Education: The Uncertainties Challenge) · novelty +0.114 adj / 0.322 raw (#54) · [project page](https://devpost.com/software/rossler-attractor)

### Team WE BALL
Welders at Chart Industries face difficulties with welds in deep and uncomfortable areas. We aim to improve the experience by designing welding torch attachments that improve reach and visibility.

Proven at Illinois Design Challenge 2023 (Second Place in Chart Industries Sponsored Challenge) · novelty +0.104 adj / 0.305 raw (#123) · [project page](https://devpost.com/software/team-we-ball)

### 3D Printed Zipper Box
Broke the zipper on your coat? Print a fix.

Proven at Repairs You Can Print Contest (20 Winners of $100 Tindie Credit) · novelty +0.104 adj / 0.297 raw (#130) · [project page](https://hackaday.io/project/34269-3d-printed-zipper-box)

### Slide Table (Working Name)
The Slide Table is an aesthetic and functional solution to both dining and decor.

Proven at New York's Next Top Makers (Popular Choice Finalist) · novelty +0.103 adj / 0.345 raw (#135) · [project page](https://devpost.com/software/slide-table-working-name)

### Upcycle Acrylic Scraps Into New Sheets and Jewelry
The quick and dirty way to turn your old acrylic scraps from laser cutting into new sheets with panini press and car jack

Proven at Supplyframe DesignLab: 2022 Hackaday Prize (Finalist: Reuse, Recycle, Revamp; Challenge 2: Reuse, Recycle, Revamp) · novelty +0.102 adj / 0.304 raw (#157) · [project page](https://hackaday.io/project/185491-upcycle-acrylic-scraps-into-new-sheets-and-jewelry)

### NextFEM Designer
NextFEM Designer is a brand new program for Finite Element Analysis and design of structures, such as buildings and bridges.

Proven at Imagine Cup 2018 (1st Place - 2018 Imagine Cup Global Online Finals) · novelty +0.098 adj / 0.339 raw (#204) · [project page](https://imaginecup.microsoft.com/Team/Index/f70baa88-52a0-445e-826e-f3f99723a31f)

### CustomScrews
Fusion 360 App which creates custom screws by different parameters.

Proven at Autodesk App Store Forge Hackathon (Autodesk Forge Hackathon Reward) · novelty +0.096 adj / 0.305 raw (#244) · [project page](https://devpost.com/software/customscrews)

<a id="theme-42"></a>
## game, players, player, games

### Every Day a New Normal
The emotional rollercoaster of the first half of 2020, in like 5 days.

Proven at ShellHacks 2020 (Xbox Challenge by Microsoft - 1st Place; Wolfram Award by Wolfram Language) · novelty +0.114 adj / 0.322 raw (#57) · [project page](https://devpost.com/software/every-day-a-new-normal)

### Bailão dos Cria
Bailão dos Cria provides the foundation for any musical Meta Horizon World. With the customizable drum machine asset and dynamic scoring system anyone can create their own musical social experience

Proven at Meta Horizon Creator Competition: Open Source Champions (Remixable World; New to MHCP Competition or Mobile) · novelty +0.099 adj / 0.299 raw (#193) · [project page](https://devpost.com/software/bailao)

### Mower Roguelite
A lawnmower roguelite where you must strategically manage your fuel while dodging rocks and mowing all the grass.

Proven at PantherHack 2026 (Best Gaming Hack) · novelty +0.098 adj / 0.336 raw (#208) · [project page](https://devpost.com/software/mower-roguelite)

### Set in the Stone Age
Set in the stone age is a survival game which requires you to balance short term survival with long term building to prosper and take down other players.

Proven at The Cambridge Game Jam 2026 (Best Art) · novelty +0.095 adj / 0.296 raw (#246) · [project page](https://devpost.com/software/set-in-the-stone-age)

<a id="theme-21"></a>
## data, disaster, weather, water

### Slophouse
Tokyo, 1999.

Proven at fal x Sequoia 72-Hour Video Hackathon (Finalist) · novelty +0.111 adj / 0.325 raw (#70) · [project page](https://cerebralvalley.ai/e/fal-x-sequoia-virtual-hackathon/hackathon/gallery/30)

### Unearthed—The Coal Mine Behind Every Light Switch
Your electricity traces back to a specific mine, a specific operator, a specific county. Unearthed names all three—and what it cost the mountain.

Proven at DEV Weekend Challenge: Earth Day Edition (Winner) · novelty +0.111 adj / 0.308 raw (#73) · [project page](https://dev.to/anchildress1/unearthed-the-coal-mine-behind-every-light-switch-234m)

### Fallout Hotels
The bombs have fallen. The old world has ended. Worst of all, you cannot find a good hotel. Struggle no longer! Fallout Hotels lets you locate hotels from around the new radioactive world.

Proven at GreatUniHack 2021 (Peak.ai challenge) · novelty +0.111 adj / 0.310 raw (#74) · [project page](https://devpost.com/software/fallout-hotels)

### Alberta stopped changing its clocks in June. 19 of 19 frontier models still put Calgary on standard time in November. (+1 similar)
On June 18, Alberta's Official Time Act came into force and the province stopped changing its clocks.

Proven at Kaggle Benchmarking Challenge (Winner) · novelty +0.101 adj / 0.301 raw (#165) · [project page](https://dev.to/jonathansolvesstuff/alberta-stopped-changing-its-clocks-in-june-19-of-19-frontier-models-still-put-calgary-on-standard-3b33)

<a id="theme-56"></a>
## game, games, fun, play

### Kongey Donk
Kongey Donk is Donkey Kong with a slightly different story line and better sound effects.

Proven at MiltonHacks 1 (Best Game) · novelty +0.111 adj / 0.324 raw (#71) · [project page](https://devpost.com/software/kongey-donk)

### Journey to the Center of the Library
The Library is a labyrinth of books designed to store the worlds most dangerous books. You find yourself in the library. Journey to it's center to escape.

Proven at Bath Game Jam 2025 (Best board game) · novelty +0.102 adj / 0.300 raw (#154) · [project page](https://devpost.com/software/journey-to-the-center-of-the-library)

### Suicide King
King Charles the VIII, often known as the Suicide King, only it wasn’t suicide. Solve the mystery !

Proven at IBM Watson VR-Unity-HTC Vive Hackathon (GeForce 1070) · novelty +0.097 adj / 0.317 raw (#217) · [project page](https://devpost.com/software/suicide-king)

<a id="theme-53"></a>
## social, media, content, website

### Guroo TV
Guroo TV is a new, improved TV guide.

Proven at Free the TV Challenge (Honorable Mentions) · novelty +0.110 adj / 0.347 raw (#76) · [project page](https://devpost.com/software/guroo-tv)

### Atone
Built for the #MeToo era, Atone helps you recognize how your music habits show support for artists whose actions you disagree with. Want change? Atone makes donating to respectable charities easy.

Proven at HACK@WPI 2020 (Best Software) · novelty +0.104 adj / 0.301 raw (#124) · [project page](https://devpost.com/software/atone)

### Hero of the Day
Satisfy your thirst for knowledge through a daily dose of history. The Hero of the Day focuses on informing others about the people that have been heroes to visible minorities and exploring their life

Proven at NSBE Hacks 2023 ($30 T-Bucks and T-shirt) · novelty +0.103 adj / 0.330 raw (#141) · [project page](https://devpost.com/software/hero-of-the-day)

### Change-My-Name
Nobody likes losing their data cause they had to make a new account! Your name is a personal identification and an expressive experience. Changing it can online be a pain, so we're here to help!

Proven at T9Hacks 2021 (Outstanding Entrepreneur) · novelty +0.099 adj / 0.291 raw (#191) · [project page](https://devpost.com/software/change-my-name)

### TVkipedia - Wikipedia auf Ihrem TV / on your TV
(scroll down for english description.

Proven at Samsung Smart TV Challenge (Germany Third Prizes) · novelty +0.096 adj / 0.302 raw (#240) · [project page](https://devpost.com/software/tvkipedia-wikipedia-auf-ihrem-tv-on-your-tv)

### No Frizz Rizz
Many curly-haird women are called unprofessional for their natural hair. No Frizz Rizz will empower and provide education on economically & ecologically sustainable hair care and daily hair tips

Proven at InnovateHER (Sustainability - First Place Prize) · novelty +0.095 adj / 0.293 raw (#250) · [project page](https://devpost.com/software/no-frizz-rizz)

### Lavender Saloon
An educational webpage where users walk through a haunted saloon and learn about forgotten parts of LGBTQ+ history that took place in the Wild West.

Proven at Sego Lily Hacks (General Track - 1st Place) · novelty +0.095 adj / 0.296 raw (#252) · [project page](https://devpost.com/software/lavender-saloon)

<a id="theme-29"></a>
## website, code, web, css

### Cowgary
Follow Gary, the mayor of Cowgary, in his quest to secure the Amazoon Headquarters (HQ) by convincing Beff Jezos to stay in Cowgary.

Proven at CalgaryHacks 2020 (Third Place) · novelty +0.110 adj / 0.308 raw (#78) · [project page](https://devpost.com/software/cowgary)

### Eeze.io OctoberCMS Plugin
OctoberCMS plugin to easily integrate with eeze.io

Proven at HackRegina Winter 2019 Hackathon (Wolfram Award) · novelty +0.106 adj / 0.335 raw (#108) · [project page](https://devpost.com/software/oc-eezeauth-plugin)

### GAT Nametag SC8
A small OLED nametag addon that keeps your name always upright.

Proven at Supercon 8 - Add On Contest (Best Communication) · novelty +0.096 adj / 0.296 raw (#241) · [project page](https://hackaday.io/project/198536-gat-nametag-sc8)

<a id="theme-28"></a>
## blockchain, contract, decentralized, smart

### Starport plugin system
Extend starport commands using hashicorp/go-plugin

Proven at Cosmos HackAtom VI (Starport Prize: Starport - A Plugin System -1st Prize) · novelty +0.109 adj / 0.311 raw (#86) · [project page](https://devpost.com/software/starpot-plugin-system)

### Send the list of Network Services to Cisco Webex Teams
This project enables users to fetch the configured services on the NSO, store their count and extract services name as EnvVariable, and using this variable send the message in Cisco Webex Teams.

Proven at The Postman API Hack (Blastoff Prize (all participants with an eligible submission)) · novelty +0.102 adj / 0.304 raw (#142) · [project page](https://devpost.com/software/send-the-list-of-network-services-to-cisco-webex-teams)

### Akoma Ntoso Converter (+1 similar)
Akoma Ntoso Converter is a set of simple tools for converting US and UK legislative documents to the Akoma Ntoso document format.

Proven at Legislative XML Data Mapping (First Place) · novelty +0.102 adj / 0.297 raw (#146) · [project page](https://devpost.com/software/akoma-ntoso-converter)

<a id="theme-37"></a>
## data, model, learning, machine

### Typed Entity Expectations
Expectations for various entities in the world.

Proven at Great Expectations: Build the Shared, Open Standard of Data Quality (3rd Place - Merged contributions to Typed Entities; Unexpected Greatness) · novelty +0.107 adj / 0.309 raw (#99) · [project page](https://devpost.com/software/typed-entity-expectations)

<a id="theme-2"></a>
## car, parking, traffic, driving

### Smarter Sitz (◠‿◠)
Weniger Stau beim Einsteigen am Gleis durchs gezielte Finden von freien Sitzplätzen und Einsetzen von weiteren Zügen.

Proven at BVG Urban Mobility Hackathon 2018 (DB mindbox) · novelty +0.107 adj / 0.302 raw (#100) · [project page](https://devpost.com/software/smarter-sitz-szm1i4)

### Drive Faster
Online drivers license submissions

Proven at Reboot Hack Iceland (Digital Iceland Challenge - Winner) · novelty +0.098 adj / 0.306 raw (#195) · [project page](https://devpost.com/software/drive-faster)

<a id="theme-34"></a>
## music, song, songs, spotify

### Audition Aid
Streamlining the process of finding audition pieces for musical theater.

Proven at WiC Hacks (Best Microsoft Hack: Sponsored by Microsoft) · novelty +0.105 adj / 0.334 raw (#117) · [project page](https://devpost.com/software/audition-aid)

### WTSR 91.3FM Web Player
A web player for a trend-setting 1500-watt non-commercial educational radio station serving Mercer and Bucks County.

Proven at HackTCNJ 2018 (Best Technical Achievement) · novelty +0.098 adj / 0.321 raw (#196) · [project page](https://devpost.com/software/wtsr-91-3-fm-web-player)

<a id="theme-31"></a>
## voting, political, vote, election

### HallPass
Council meetings run 7 hours, in English only. HallPass lets residents ask what happened in Armenian, Spanish and 4 more languages, with video receipts for every answer.

Proven at JEWEL CITY HACKS 6.0 (GRAND CHAMPION; BEST SOFTWARE HACK; BEST ELEVENLABS PROJECT) · novelty +0.105 adj / 0.304 raw (#120) · [project page](https://devpost.com/software/hallpass-8pr42m)

### 25A
Enforcing the right to free education for disadvantaged children under the Right to free and compulsory Edu. Act 2012

Proven at SDG Hackathon (1st Prize) · novelty +0.100 adj / 0.297 raw (#179) · [project page](https://devpost.com/software/25a)

### ForceGR
ForceGR - A comprehensive Government Relations tool that is a Force to be reckoned with!

Proven at Salesforce $1 Million Hackathon 2014 (Best Node Open Source Project) · novelty +0.096 adj / 0.329 raw (#236) · [project page](https://devpost.com/software/forcegr-636vf)

<a id="theme-32"></a>
## farmers, crop, plant, plants

### Rhizotomos
Which plant did Dioscorides mean? Claude repeats the Kew/ZHAW plant-identity method on the Greek of De materia medica, and every step is scored against the experts' own data.

Proven at EthnoHack (Best Scientific Rigor Award) · novelty +0.105 adj / 0.303 raw (#121) · [project page](https://devpost.com/software/rhizotomos)

<a id="theme-36"></a>
## detection, fake, data, suspicious

### Narcore
An AI undercover agent to detect and intercept online drug advertising.

Proven at UC Berkeley AI Hackathon 2026 (Best Use of Browserbase) · novelty +0.104 adj / 0.301 raw (#128) · [project page](https://devpost.com/software/narcore)

### Libertas: Innocence Asserted
Libertas uses 6 AI agents to analyze parole transcripts, detect wrongful convictions against 3,400+ exonerations, identify bias, and generate legal forms, cutting review time from hours to minutes.

Proven at Hack for Social Impact 2025 (First place) · novelty +0.102 adj / 0.303 raw (#145) · [project page](https://devpost.com/software/libertas-innocence-asserted)

<a id="theme-51"></a>
## unity, virtual, reality, oculus

### Vive Lighthouse Sync Cable Reel
A hand-cranked reel for managing the Vive sync cable in a portable VR setup

Proven at 3D Printed Gears, Pulleys, and Cams Contest (Runner-up) · novelty +0.102 adj / 0.299 raw (#150) · [project page](https://hackaday.io/project/163470-vive-lighthouse-sync-cable-reel)

<a id="theme-48"></a>
## map, location, maps, google

### CineTrailer
CineTrailer.tv is the TV service which shows the latest updates about movies you can find in theatres and on DVD.

Proven at Samsung Smart TV Challenge (UK Second Prize; UK Popular Choice Awards) · novelty +0.102 adj / 0.344 raw (#155) · [project page](https://devpost.com/software/cinetrailer)

<a id="theme-9"></a>
## game, earth, environment, environmental

### Jump Up (天天向上)
Frog standing on a lotus leaf, you can jump up then the frog will Jump to the Lotus leaf.For example, the leaves at the top, then your left hand over the head and jump up, the frog will jump on the leaves, but your right hand over the…

Proven at Extreme Android Challenge 2014 (Honorable Prize) · novelty +0.100 adj / 0.328 raw (#169) · [project page](https://devpost.com/software/jump-up)

<a id="theme-22"></a>
## food, waste, grocery, restaurants

### Carinderia PH
Carinderia PH is an on-demand food delivery service for the local Filipino eatery, similar to UberEats and Postmates. It helps small businesses like "Carinderias" during the pandemic.

Proven at Facebook Hackathon: Messaging (Second Place) · novelty +0.100 adj / 0.299 raw (#170) · [project page](https://devpost.com/software/karinderya-bot)

<a id="theme-4"></a>
## medical, patients, patient, healthcare

### Abortion Access: Judicial Bypasses in Philadelphia
From finding a provider to navigating the judicial bypass process and obtaining funding, we provide people with information needed to make informed decisions about their reproductive health care

Proven at Philadelphia Social Justice Hackathon (Third Place) · novelty +0.099 adj / 0.301 raw (#189) · [project page](https://devpost.com/software/minors-accessing-abortions)

### PledgeCheck
Approve at-home iPLEDGE pregnancy tests in one tap, with fraud checks and an audit trail that proves you met the FDA's anti-falsification rule.

Proven at HackGT 13: Seaside Market (MLH: Best use of Vultr) · novelty +0.096 adj / 0.296 raw (#239) · [project page](https://devpost.com/software/pledgecheck-qrusc1)

<a id="theme-52"></a>
## voice, speech, audio, text

### Modern See n’ Say
What’s old is new again! Let’s take the beloved Fisher Price See n’ Say from the 1960’s and bring it into the modern era!

Proven at IoT Hack Day 2019 (Cash Prize) · novelty +0.098 adj / 0.295 raw (#205) · [project page](https://devpost.com/software/modern-see-n-say)

<a id="theme-43"></a>
## travel, trip, flight, destination

### Trashed Tickets
View deleted tickets of contact and restore them within a ticket.

Proven at The Freshworks Refresh App Challenge (Entrepreneurs) · novelty +0.097 adj / 0.325 raw (#213) · [project page](https://devpost.com/software/trashed-tickets)

### Fly Lehigh
Fly Lehigh is a flight simulator set in the Lehigh Valley and is meant for everybody to learn more about where they live.

Proven at Leh-Laf Hackathon (Amazon Gift Cards and Smart Switches) · novelty +0.095 adj / 0.310 raw (#251) · [project page](https://devpost.com/software/fly-lehigh)

<a id="theme-59"></a>
## nft, blockchain, nfts, wallet

### UnionD
Unions, decentralised. UnionD is Union-as-a-Service for labor in the 21st century.

Proven at Consensus 2016 BUILDING BLOCKS HACKATHON (Consensus2016 Building Blocks Hackathon Honorable mention) · novelty +0.096 adj / 0.288 raw (#234) · [project page](https://devpost.com/software/uniond-1xqsh6)

<a id="theme-26"></a>
## wallet, secure, private, contract

### RuneCarver - Kong Blåtand (+1 similar)
A virtual guestbook, where visitors can connect to runestones located at various locations and write their name or a message with runic script to other visitors.

Proven at Techathon (Special Harald Blåtand Prize) · novelty +0.096 adj / 0.304 raw (#238) · [project page](https://devpost.com/software/konge-blatand)

<a id="theme-40"></a>
## job, career, resume, skills

### Acorn Qualification App
Acorn is an app in the Qualification Category that makes it easy for a Certification Body to determine remote audit eligibility by providing a clean interface for flagging and geospatial analysis

Proven at DocuSign Good Code Hackathon (Best Qualification App; Bonus - Best Use of Esri) · novelty +0.096 adj / 0.295 raw (#245) · [project page](https://devpost.com/software/acorn-qualification-app)


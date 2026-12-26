// Search for the page: ranks by where words match, knows related words, forgives typos. No network, no model.
const SKIP = new Set(("a an the and or of for to in on at by with from that this which who what is are was be can could it its i me my we our you your some any "
  + "something anything someone thing things app apps application project projects idea ideas tool tools website site make makes making made build builds building built "
  + "create help helps helping use uses using runs run running people person want let lets do does like about").split(" "));
// Words people use for the same thing. A search for one also finds the others, ranked lower.
const RELATED = `blind|visually impaired|low vision|vision impaired|screen reader|braille
deaf|hard of hearing|hearing impaired|sign language|asl|captions
disabled|disability|accessibility|accessible|assistive|wheelchair|aac
talk|speak|speech|conversation|communicate|communication
music|musical|musician|song|melody|synth|synthesizer|instrument|piano|guitar|midi
sound|audio|acoustic|noise
game|gaming|gameplay|arcade|playable|multiplayer
fun|playful|silly|toy|game
map|maps|geospatial|gis|satellite|geography
robot|robotic|robotics|rover|humanoid|robot arm|quadruped
drone|uav|quadcopter|vtol
doctor|clinician|physician|medical|clinical|hospital
medical|medicine|health|healthcare|clinical|patient|diagnosis
imaging|mri|x ray|ct scan|radiology|ultrasound
mental health|therapy|therapist|anxiety|depression
fitness|workout|exercise|gym|running coach
food|recipe|cooking|meal|restaurant|nutrition|grocery
farm|farming|farmer|agriculture|crop|crops|orchard|soil
climate|carbon|emissions|sustainability|environmental|wildfire|flood
energy|battery|solar|power grid|electricity
school|student|students|teacher|classroom|education|learning
kid|kids|child|children|toddler
elderly|seniors|dementia|alzheimer|caregiver
money|finance|financial|budget|bank|invoice|investment|investing
stocks|stock market|trading|investment
law|legal|lawyer|contract|court
job|jobs|hiring|resume|interview|recruiting
car|vehicle|automotive|driving|driver
travel|trip|flight|flights|tourism
space|satellite|orbit|astronomy|telescope
photo|photos|image|images|picture|camera
video|videos|film|movie
draw|drawing|sketch|paint|painting|art
art|artwork|artist|generative art|painting
design|designer|figma|ui
3d|cad|blender|mesh|gaussian splat
print|3d print|3d printed|3d printer
write|writing|writer|essay|notes
keyboard|typing|keycaps
hardware|pcb|circuit|embedded|microcontroller|arduino|raspberry pi|esp32
wearable|smartwatch|glasses|wristband|ring
glasses|smart glasses|ar glasses|headset
ar|augmented reality|mixed reality
vr|virtual reality|headset
offline|on device|local|locally|laptop|edge
llm|language model|gpt|chatbot
ai|llm|machine learning|neural
agent|agents|agentic
code|coding|programming|developer|ide
security|hacking|vulnerability|malware|reverse engineering
privacy|private|anonymous
database|sql|postgres|sqlite
terminal|cli|command line|shell
browser|web|webgpu|wasm
voice|speech|spoken
translate|translation|translator|multilingual
emergency|disaster|rescue|first responder|911
brain|eeg|neural interface|neuroscience
biology|protein|dna|genome|genomics
chemistry|molecule|molecular|drug discovery
gesture|gestures|hand tracking|hands`.split("\n").map(line => line.split("|"));

const normal = text => text.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
const stem = word => word.length > 4 && word.endsWith("ies") ? word.slice(0, -3) + "y" : word.length > 3 && /[^su]s$/.test(word) ? word.slice(0, -1) : word;
// The word itself and its endings: robot finds robots and robotic, but car doesn't find cargo.
const ENDINGS = "(?:s|es|ed|er|ers|ing|ic|ics|al)?";
const pattern = terms => new RegExp(` (?:${terms.map(term => stem(term) + (term.length > 2 ? ENDINGS : "")).join("|")})(?= )`, "gu");

// One edit apart: a letter missing, added, changed or two swapped.
function near(a, b) {
  if (Math.abs(a.length - b.length) > 1) return false;
  let i = 0, j = 0;
  while (a[i] === b[i] && i < a.length) i++;
  while (a.at(-1 - j) === b.at(-1 - j) && j < Math.min(a.length, b.length) - i) j++;
  const x = a.slice(i, a.length - j), y = b.slice(i, b.length - j);
  return x.length < 2 && y.length < 2 || x.length === 2 && x[0] === y[1] && x[1] === y[0];
}

export function index(projects) {
  const known = new Map();
  for (const p of projects) {
    p.fields = [[p.title, 6], [p.topics.join(" . "), 4], [p.pitch, 3], [p.hackathon, 2], [p.writeup, 1]].map(([text, weight]) => [` ${normal(text)} `, weight]);
    for (const word of new Set(p.fields.flatMap(([text]) => text.split(" ")))) known.set(word, (known.get(word) ?? 0) + 1);
  }
  return { projects, known };
}

/** Best matches first, with the words to highlight and the corrected search if there was a typo. */
export function search({ projects, known }, query) {
  let tokens = normal(query).split(" ").filter(Boolean);
  if (!tokens.length) return { found: projects, marks: null, corrected: "" };
  let fixed = false, typing = "";
  tokens = tokens.map((token, i) => {
    if (SKIP.has(token) || known.has(token) || known.has(stem(token)) || token.length < 4) return token;
    // The last word may still be being typed.
    if (i === tokens.length - 1 && [...known.keys()].some(word => word.startsWith(token))) { typing = token; return token; }
    const best = [...known].filter(([word]) => word.length > 3 && near(token, word)).sort((a, b) => b[1] - a[1])[0]?.[0];
    fixed ||= Boolean(best);
    return best ?? token;
  });
  const corrected = fixed ? tokens.join(" ") : "";
  // Phrases such as "sign language" count as one idea.
  const text = ` ${tokens.join(" ")} `, phrases = [...new Set(RELATED.flat())].filter(term => term.includes(" ") && text.includes(` ${term} `));
  let left = text;
  for (const phrase of phrases) left = left.replace(` ${phrase} `, "  ");
  const all = left.split(" ").filter(Boolean), useful = all.filter(token => !SKIP.has(token));
  const ideas = [...phrases, ...useful];
  if (!ideas.length) ideas.push(...all);
  const terms = [...new Set(ideas)].map(idea => {
    const same = RELATED.filter(group => group.some(term => stem(term) === stem(idea))).flat().filter(term => stem(term) !== stem(idea));
    return { exact: idea === typing ? new RegExp(` ${idea}[\\p{L}\\p{N}]*(?= )`, "gu") : pattern([idea]), related: same.length ? pattern([...new Set(same)]) : null };
  });
  const scores = projects.map(p => terms.map(({ exact, related }) => {
    let score = 0;
    for (const [text, weight] of p.fields) {
      if (text.search(exact) >= 0) score += weight;
      else if (related && weight > 1 && text.search(related) >= 0) score += weight * .4;
    }
    return score;
  }));
  // Rare words say more than common ones, and a match in the title or pitch says more than one deep in the writeup.
  const rarity = terms.map((_, t) => Math.log(1 + projects.length / (1 + scores.filter(s => s[t]).length)));
  const total = scores.map(s => s.reduce((sum, x, t) => sum + (x ? rarity[t] * x / (x + 3) : 0), 0));
  const hits = scores.map(s => s.filter(Boolean).length);
  // A long sentence rarely matches word for word, so most of its words are enough.
  const enough = Math.min(Math.max(1, ...hits), terms.length > 2 ? Math.ceil(terms.length * .6) : terms.length);
  const order = projects.map((_, i) => i).filter(i => hits[i] >= enough).sort((a, b) => total[b] - total[a]);
  return { found: order.map(i => projects[i]), marks: terms.flatMap(({ exact, related }) => related ? [exact, related] : [exact]), corrected };
}

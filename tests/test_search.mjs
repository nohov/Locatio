import assert from "node:assert/strict";
import { index, search } from "../locatio/search.js";

const project = (title, pitch = "", topics = [], writeup = "") => ({ title, pitch, topics, hackathon: "", writeup });
const all = index([
  project("SignBridge", "Turns sign language into speech"), project("Robotic arm", "Folds laundry"), project("Laundry log", "Notes", [], "We first tried a robot"),
  project("Cargo shear", "Cuts Rust dependencies"), project("Car dash", "A screen for your car"), project("Tumor finder", "Reads an MRI for clinicians"), project("Tumor finder pro", "MRI"),
]);
const titles = query => search(all, query).found.map(p => p.title);

assert.equal(titles("").length, 7);
assert.deepEqual(titles("robots"), ["Robotic arm", "Laundry log"]);            // endings, and the title beats the writeup
assert.deepEqual(titles("car"), ["Car dash"]);                                 // not cargo
assert.equal(titles("help deaf people talk")[0], "SignBridge");                // related words, filler ignored
assert.equal(titles("medical imaging")[0], "Tumor finder");
assert.equal(search(all, "robotci").corrected, "robotic");                     // typo
assert.deepEqual(titles("robo"), ["Robotic arm", "Laundry log"]);              // still typing
assert.equal(search(all, "robo").corrected, "");
assert.deepEqual(titles("zzzzqqq"), []);
assert.deepEqual(titles("c++ (.*"), []);                                       // symbols are not patterns
assert.equal(titles("an mri app").length, 2);                                  // filler is ignored

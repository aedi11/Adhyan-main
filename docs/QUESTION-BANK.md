# Introduction to Electrical Engineering: question bank

Course on adhyaan.ai. Syllabus: NPTEL "Introduction to Electrical Engineering", Prof. Bhim Singh, IIT Delhi
(Lecture 1, the introduction, is skipped; Lectures 2 to 39 are mapped into 21 topics).

## What is in the zip

`Downloads\Introduction-to-Electrical-Engineering-Question-Bank.zip` (about 1.9 MB) holds 21 PDFs, one per topic,
about 13 pages each. The unzipped copy is the folder of the same name next to it.

Each PDF has 100 four-option multiple-choice questions. Every question shows its answer letter and a one-line
worked solution (formula, substitution, result). Questions are in random order within the topic.

The PDFs show one version of each question. The website also holds 5 more re-computed versions of every
numerical question, which the PDFs do not show.

## Numbers

| | Count |
| --- | --- |
| Topics | 21 |
| Questions in the PDFs | 2,100 (100 per topic) |
| Generated numerical questions | 1,620 (answers computed by formula) |
| Curated conceptual questions | 480 (written from the textbooks) |
| Extra figure questions from the IIT Delhi lecture quiz | 66 (website only, not in the PDFs) |
| Total on the website | 2,166 |
| Versions including variants (website) | 10,113 |

## The 21 topics

| # | Topic | Numerical | Conceptual | Covers |
| --- | --- | --- | --- | --- |
| 1 | Circuit Elements (R, L, C, Diode) | 60 | 40 | Linear/non-linear elements, R, L, C and the diode |
| 2 | DC Circuit Analysis (KCL, KVL, Mesh & Nodal) | 75 | 25 | Sources, source transformation, KCL/KVL, mesh and nodal analysis |
| 3 | Network Theorems | 80 | 20 | Thevenin, Norton, superposition, maximum power transfer |
| 4 | First-Order Transients (RL, RC) | 80 | 20 | Natural and step response of RL and RC circuits |
| 5 | Second-Order Transients (RLC) | 80 | 20 | Source-free and step response of series/parallel RLC |
| 6 | Single-Phase AC Circuits | 79 | 21 | Sinusoids, phasors, RMS, impedance, AC power |
| 7 | Resonance in AC Circuits | 78 | 22 | Series and parallel resonance, Q factor, bandwidth |
| 8 | Three-Phase AC Circuits | 78 | 22 | Star/delta, line and phase quantities, three-phase power |
| 9 | Diode Circuits (Rectifiers, Clippers, Clampers) | 78 | 22 | Half-wave, full-wave, bridge rectifiers, clippers, clampers |
| 10 | Two-Port Networks | 78 | 22 | Z, Y, hybrid and ABCD parameters; reciprocity, symmetry |
| 11 | Bipolar Junction Transistor (BJT) | 76 | 24 | Construction, configurations, biasing, characteristics |
| 12 | Operational Amplifiers | 78 | 22 | Ideal op-amp, inverting/non-inverting, summing, integrator |
| 13 | Digital Circuits | 76 | 24 | Logic gates, Boolean algebra, number systems, K-maps |
| 14 | Magnetic Circuits | 78 | 22 | MMF, reluctance, flux density, B-H curve |
| 15 | Transformers | 77 | 23 | EMF equation, losses, efficiency, regulation, testing |
| 16 | Electromechanical Energy Conversion | 80 | 20 | Field energy, coenergy, force of alignment, energy balance |
| 17 | DC Machines | 77 | 23 | EMF and torque equations, characteristics, speed control |
| 18 | Three-Phase Induction Motor | 77 | 23 | Rotating field, slip, rotor frequency, torque, starting |
| 19 | Single-Phase Induction Motor | 80 | 20 | Double revolving field theory, starting methods |
| 20 | Synchronous Machines | 77 | 23 | Synchronous speed, excitation, V-curves, regulation |
| 21 | Star-Delta Transformation & Equivalent Resistance | 78 | 22 | Star-delta conversion, equivalent resistance, Wheatstone bridge |

## How the questions were made

- **Numerical questions:** a small program per question type draws random values, computes the answer by
  formula, and writes the worked solution from the same values. The answer is never typed in by hand, so the key
  matches the numbers. Wrong options come from typical mistakes (for example, series instead of parallel).
  Every option set has four distinct values.
- **Conceptual questions:** standard facts and definitions from the prescribed textbooks (Sadiku, Boylestad,
  per the syllabus), written as four-option questions with a one-line reason.
- No AI model decides any answer.

## How it is used on the website

- **Full Test:** 10 tests of 100 questions, 2 hours. Every topic contributes 4 questions, and 16 topics
  contribute a fifth. The topics that get the fifth rotate from test to test. Questions run in syllabus order.
- **Part Test:** one topic, 50 questions, 1 hour, a fresh draw from that topic's 100 on every attempt.
- **Per student:** different questions, different re-computed values, a mix of single choice, true/false
  and typed numeric answers, and shuffled options. Grading is on the server.

## Known limits (be honest about these)

- **Some values are unrealistic.** `verify` now checks physical realism, and it flags 95 questions: mostly
  capacitors of 2 to 18 farads ("A 4 F capacitor is charged to 10 V") where real circuit capacitors are microfarads.
  The answers are correct; the values should be changed in the generators. Nothing breaks a physical law.
- **The 480 conceptual questions and the 66 Lecture Quiz-I questions have not been signed off** by the subject
  expert (546 in `review.csv`). The quiz questions also have no worked solutions.
- **Arithmetic:** the solution of 7,781 numerical versions is re-computed independently, with 0 mismatches. (The 54
  flagged earlier were the checker reading equations such as `7+5 = 11+x` as sums; it now skips them.)
- **The PDFs show one version per question.** The 66 figure questions are not in them.

## Where the files are

| What | Path |
| --- | --- |
| Zip and unzipped PDFs | `C:\Users\Duke\Downloads\Introduction-to-Electrical-Engineering-Question-Bank` |
| Bank used by the website (written by `pipeline.py build`) | `src/lib/data/courses/intro-electrical-engineering.json` |
| Generators (all 21 topics) | `content/subjects/intro-electrical-engineering/generators.py` |
| Lecture Quiz-I questions (66, with figures in `public/ell100/`) | `content/subjects/intro-electrical-engineering/imports/ell100-lecture-quiz-1.json` |
| Subject manifest (topics, syllabus items, thresholds) | `content/subjects/intro-electrical-engineering/subject.json` |
| Shared generator helpers | `scripts/qbank/lib.py` |
| Pipeline (ingest, verify, build) and how to use it | `scripts/qbank/pipeline.py`, `content/README.md` |
| Pipeline plan for the next steps | `docs/PIPELINE-IMPLEMENTATION-PLAN.md` |
| Pipeline answers for the professor | `docs/Adhyan-Pipeline-Documentation.pdf` |

## Regenerating the PDFs

```bash
python content/subjects/intro-electrical-engineering/generators.py all
```

This rewrites the 21 PDFs into the folder named by `OUT_DIR` at the top of that file (the Downloads folder above).
It needs `reportlab` and the Arial font. Re-zip the folder afterwards if you want a fresh zip.

To check the bank, run `python scripts/qbank/pipeline.py verify intro-electrical-engineering`.
It writes a report to `content/subjects/intro-electrical-engineering/reports/`.

Note: the PDFs and the website bank are generated from the same code and seeds, but the PDFs use their own
random draw, so a question's values in the PDF can differ from its first version on the website.

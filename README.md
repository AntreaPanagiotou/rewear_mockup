# ReWear the Unexpected — Homework 3 / Εργασία 3

**Documentation / Τεκμηρίωση:** [English](#english--homework-3) · [Ελληνικά](#ελληνικά--εργασία-3)

---

## English — Homework 3

**Status:** Interactive Flutter **mockup** (HW3), not a production app. The V2 UI is retained and a trained Decision Tree (CART) is used to rank existing reuse/upcycling ideas. This repository contains the synthetic-data generator, training code, exported model, Flutter integration and tests.

## What the mockup does

1. Select an existing object from the catalogue.
2. Select an occasion and a style (or the open-ended “Any / Surprise me” options).
3. See suggestions for the selected object, ranked by predicted synthetic relevance, and optionally suggestions for other objects.
4. Open an idea to see its steps, estimated time, schematic before/after illustration and safety notes. The interface supports Greek and English, search and favourites.

**Important:** The model does **not** invent new transformations or learn from real user behaviour. It ranks the **120 predefined ideas** covering **40 objects**. The project is an educational prototype; it has no backend, accounts or real user-feedback dataset.

## Repository structure

```text
ReWear_Flutter/
  lib/main.dart                        Flutter UI and recommendation ranking
  lib/recommendation_model.dart        Dart interpreter for exported CART
  assets/data/recommendations.json     120 original recommendation records
  assets/ml/decision_tree.json         Model loaded by the app
  test/recommendation_model_test.dart   Flutter model tests
  pubspec.yaml / pubspec.lock
ml/
  generate_synthetic_data.py          Synthetic-data generation
  train_model.py                       Train/validate/test and export CART
  requirements.txt                    Python dependencies
  data/                                4,000-row CSV, catalogue, manifest
  models/                              joblib model, JSON tree, metrics, split IDs
  test_*.py                            Generator/training unit tests
verification/                          Independent Python integration/audit tests
README.md                              This file
STAGE6_DELIVERY_NOTES.md               Deliverables and known issues
```

**Packaging note:** The supplied HW3 package contains updated Flutter source/assets/configuration and ML files; it is intended to be **merged into the existing ReWear Flutter repository**, preserving its generated platform folders (`web/`, `android/`, `ios/`, etc.) and any existing Git files. These platform files were not provided for this package, so the ZIP alone must not be described as a fully scaffolded standalone Flutter project. In VS Code, work from the existing `ReWear_Flutter` folder containing `pubspec.yaml`.

## Data: synthetic examples, not real ratings

`ml/generate_synthetic_data.py` draws **4,000 unique pairs** of `(candidate idea, selected occasion, selected style)` from 120 × 9 × 15 = 16,200 possible combinations, with a reproducible seed (`20261218`). All 120 ideas are retained. Class counts were deliberately sampled as:

| Synthetic relevance label | Meaning | Rows |
|---|---|---:|
| `0` | Low | 2,000 |
| `1` | Partial | 1,400 |
| `2` | High | 600 |

Labels use *designed* compatibility relationships: exact occasion/style match, or related occasion/style groups. Only **four binary features** enter the trained tree: `occasion_exact`, `style_exact`, `occasion_related`, `style_related`. Other CSV metadata are included for traceability, not model inputs. The class frequencies are sampling choices, **not estimates of user behaviour**.

Regenerate the CSV from the `ml/` directory:

```powershell
python generate_synthetic_data.py --source data/recommendations.json --output data/synthetic_relevance.csv --manifest data/dataset_manifest.json --rows 4000
```

## Training and evaluation

Uses `DecisionTreeClassifier` (CART, Gini criterion) from scikit-learn. To avoid training/test overlap of the same objects, records are split by `object_id` (24 train objects / 8 validation / 8 test objects): 2,444 / 764 / 792 rows. Candidate tree depth is selected using validation macro-F1 (tie-break: simpler tree), then evaluated on the held-out test objects.

Selected model: **depth 4**, **15 nodes**. On the **synthetically labelled test set**, accuracy = **100%**, macro-F1 = **1.000**. This **only demonstrates that CART learned the rules used to manufacture the labels**. It is not evidence that recommendations are correct for real-world users. The V2 score-to-class baseline got approximately 72.1% test accuracy, but that comparison is illustrative since V2 originally produced rankings rather than 0/1/2 classes. Further detail: `ml/models/evaluation.json`.

Reproduce training from `ml/`:

```powershell
python -m pip install -r requirements.txt
python train_model.py --data data/synthetic_relevance.csv --out models
python -m unittest -v test_generate_synthetic_data.py test_train_model.py
```

`ml/models/trained_model.joblib` is the fitted Python object (**load only if trusted**); `ml/models/decision_tree.json` is the portable export. The deployed copy at `ReWear_Flutter/assets/ml/decision_tree.json` must be kept synchronized if retraining.

## How Flutter uses the trained tree

`ReWear_Flutter/lib/recommendation_model.dart` reads `assets/ml/decision_tree.json`, validates the feature schema and tree structure, computes the four binary inputs for each candidate and follows **the trained JSON tree** to predict relevance class 0, 1 or 2. `main.dart` ranks ideas by class. Ties use difficulty, estimated time and stable ID; tie-breaking is UI logic, **not ML**. If the model fails to load, V2 scoring is used as an explicit fallback and indicated in the UI.

The `any` occasion/style selections do not appear in the training data. The prototype handles them by evaluating supported explicit choices and taking the maximum predicted class. If both are `any`, candidates tie at class 2, then secondary ordering takes over. This is documented behaviour, **not user personalization**.

## Run the Flutter mockup

On Windows, in the existing `ReWear_Flutter` project directory (replace the Flutter installation path if different):

```powershell
C:\src\flutter\bin\flutter.bat pub get
C:\src\flutter\bin\flutter.bat analyze
C:\src\flutter\bin\flutter.bat test
C:\src\flutter\bin\flutter.bat run -d edge
```

The user executed these on **18 December 2026**: dependency resolution succeeded; `flutter analyze` reported **No issues found** after changing the test import to `package:rewear_unexpected/recommendation_model.dart`; `flutter test` returned **6 tests passed**; the mockup opened in Edge. Manual checks showed correct ordering for *Hand towel → Festival → Streetwear* (wrist cuff first), a visible notice for *Hand towel → Festival → Casual* (no exact match), working favourites within the session and English interface. These are **sample checks**, not exhaustive UI/browser compatibility certification. There was no reported `flutter build web` success.

Run the independent portable Python checks from the repository root:

```powershell
python -m unittest discover -s verification -p "test_*.py" -v
```

These verify the consistency of the catalogue, exported tree and simulated integration; they are not a replacement for Flutter tests.

## Known issues and attempted mitigations

1. **Favourites do not persist across restart in the user's tested environment.** During a session they display and can be saved. Existing `shared_preferences` read/write code remains in place; persistence was not repaired or root-caused. For this mockup, persistent favourites were not required by the team's agreed scope. Do not claim permanent storage works. Possible future investigation: browser origin/storage settings, private browsing/storage restrictions, and consistent launch URL; verify changes experimentally.
2. **Some occasion/style combinations have no exact match.** Of 283 fully specified combinations allowed by per-object filters, 165 lack a simultaneous exact-match idea. Mitigation implemented: Greek/English notice on the options and results screens and ranked alternative suggestions; examples were tested in Edge.
3. **No genuine user-preference validation.** Synthetic labels encode explicit design rules, so 100% synthetic test performance is not a real-world recommendation quality estimate. Mitigation: group-disjoint holdout, class-level reports and this disclosure. Actual evaluation would need independent users or expert ratings.
4. **Open-ended `any` selection may be uninformative.** The aggregation rule can tie all ideas, so results rely on secondary ordering. This is deliberately documented rather than presented as learned personalization.
5. **Deployment not yet verified.** A new production/web build and updated GitHub Pages deployment were not confirmed. Run build/deployment checks before claiming the public website has been updated.

## Submission / GitHub

Merge the files from this package into the existing repository. Keep the existing platform folders and other project files. From the repository root, review `git status`, then commit and push changes to the team's GitHub branch/repository **only after verifying what is being committed**. A suggested commit message is `HW3: integrate trained decision tree recommender and documentation`.

The preparation of this ZIP **does not push anything to GitHub**. See `STAGE6_DELIVERY_NOTES.md` for the final checklist.


---

## Ελληνικά — Εργασία 3

**Κατάσταση:** Διαδραστικό **mockup** σε Flutter για την HW3, όχι ολοκληρωμένη εφαρμογή παραγωγής. Διατηρείται το περιβάλλον της V2 και χρησιμοποιείται εκπαιδευμένο Δέντρο Αποφάσεων (Decision Tree / CART) για την κατάταξη υπαρχουσών ιδεών επαναχρησιμοποίησης και δημιουργικής μετατροπής αντικειμένων. Το αποθετήριο περιλαμβάνει παραγωγή συνθετικών δεδομένων, κώδικα εκπαίδευσης, εξαγόμενο μοντέλο, ενσωμάτωση στο Flutter και ελέγχους.

### Τι κάνει το mockup

1. Ο χρήστης επιλέγει ένα αντικείμενο από τον διαθέσιμο κατάλογο.
2. Επιλέγει περίσταση και στυλ ή τις γενικές επιλογές «Οποιαδήποτε» / «Έκπληξέ με».
3. Βλέπει ιδέες για το αντικείμενο, ταξινομημένες σύμφωνα με την προβλεπόμενη συνθετική συνάφεια, και προαιρετικά προτάσεις για άλλα αντικείμενα.
4. Ανοίγει μια ιδέα για να διαβάσει τα βήματα, τον εκτιμώμενο χρόνο, σχηματική εικονογράφηση πριν/μετά και σημειώσεις ασφαλείας. Υποστηρίζονται ελληνικά και αγγλικά, αναζήτηση και αγαπημένα.

**Σημαντικό:** Το μοντέλο **δεν δημιουργεί νέες μετατροπές** και δεν μαθαίνει από πραγματική συμπεριφορά χρηστών. Κατατάσσει **120 προκαθορισμένες ιδέες** για **40 αντικείμενα**. Πρόκειται για εκπαιδευτικό πρωτότυπο χωρίς backend, λογαριασμούς ή πραγματικό σύνολο αξιολογήσεων χρηστών.

### Δομή αποθετηρίου

```text
ReWear_Flutter/
  lib/main.dart                        Διεπαφή Flutter και κατάταξη
  lib/recommendation_model.dart        Εκτέλεση του εξαγόμενου CART σε Dart
  assets/data/recommendations.json     120 αρχικές ιδέες
  assets/ml/decision_tree.json         Μοντέλο που φορτώνει το Flutter
  test/recommendation_model_test.dart   Έλεγχοι Flutter
  pubspec.yaml / pubspec.lock
ml/
  generate_synthetic_data.py          Παραγωγή συνθετικών δεδομένων
  train_model.py                       Εκπαίδευση, επικύρωση, αξιολόγηση, εξαγωγή
  requirements.txt                    Εξαρτήσεις Python
  data/                                CSV 4.000 εγγραφών, κατάλογος, manifest
  models/                              joblib, JSON, μετρικές, χωρισμός δεδομένων
  test_*.py                            Έλεγχοι Python
verification/                          Ανεξάρτητοι έλεγχοι ενσωμάτωσης
README.md                              Τεκμηρίωση σε δύο γλώσσες
STAGE6_DELIVERY_NOTES.md               Παραδοτέα και γνωστά ζητήματα
```

**Σημείωση για το πακέτο:** Το ZIP περιλαμβάνει τον ενημερωμένο κώδικα, τα assets και τις ρυθμίσεις Flutter και πρέπει να **ενσωματωθεί στο υπάρχον repository**. Διατηρούμε τους υπάρχοντες φακέλους πλατφορμών (`web/`, `android/`, `ios/` κ.λπ.) και τα στοιχεία Git. Αυτοί οι φάκελοι δεν παρασχέθηκαν για τη δημιουργία του ZIP, συνεπώς δεν πρέπει να θεωρείται αυτοτελές πλήρες Flutter project. Στο VS Code εργαζόμαστε μέσα στον υπάρχοντα φάκελο `ReWear_Flutter` που περιέχει το `pubspec.yaml`.

### Συνθετικά δεδομένα — όχι πραγματικές αξιολογήσεις

Το `ml/generate_synthetic_data.py` παράγει **4.000 μοναδικούς συνδυασμούς** `(υποψήφια ιδέα, περίσταση, στυλ)` από το σύνολο 120 × 9 × 15 = 16.200 πιθανών συνδυασμών, με σταθερό seed (`20261218`). Διατηρούνται και οι 120 ιδέες. Η δειγματοληψία δίνει σκόπιμα την εξής κατανομή:

| Ετικέτα συνθετικής συνάφειας | Σημασία | Εγγραφές |
|---|---|---:|
| `0` | Χαμηλή | 2.000 |
| `1` | Μερική | 1.400 |
| `2` | Υψηλή | 600 |

Οι ετικέτες προκύπτουν από **σχεδιασμένους κανόνες** συμβατότητας: ακριβής ή συγγενική αντιστοίχιση περίστασης και στυλ. Το δέντρο εκπαιδεύεται μόνο με τέσσερα δυαδικά χαρακτηριστικά: `occasion_exact`, `style_exact`, `occasion_related`, `style_related`. Τα υπόλοιπα πεδία του CSV υπάρχουν για ιχνηλασιμότητα, όχι ως είσοδοι του μοντέλου. Οι συχνότητες των κλάσεων είναι επιλογές δειγματοληψίας, **όχι πραγματικά στατιστικά συμπεριφοράς χρηστών**.

Για αναπαραγωγή του CSV, μέσα στον φάκελο `ml/`:

```powershell
python generate_synthetic_data.py --source data/recommendations.json --output data/synthetic_relevance.csv --manifest data/dataset_manifest.json --rows 4000
```

### Εκπαίδευση και αξιολόγηση

Χρησιμοποιείται `DecisionTreeClassifier` από το scikit-learn (αλγόριθμος CART, κριτήριο Gini). Τα δεδομένα χωρίζονται με βάση το `object_id`, ώστε το ίδιο αντικείμενο να μην εμφανίζεται ταυτόχρονα στην εκπαίδευση και στο test: **24 αντικείμενα εκπαίδευσης / 8 επικύρωσης / 8 ελέγχου**, με **2.444 / 764 / 792 εγγραφές** αντίστοιχα. Το βάθος επιλέγεται από το validation macro-F1, με προτίμηση στο απλούστερο δέντρο σε περίπτωση ισοβαθμίας, και η τελική αξιολόγηση γίνεται σε ανεξάρτητα αντικείμενα test.

Το επιλεγμένο μοντέλο έχει **βάθος 4** και **15 κόμβους**. Στο **συνθετικά επισημασμένο test set** πέτυχε **accuracy 100%** και **macro-F1 1,000**. Αυτό δείχνει μόνο ότι το CART έμαθε τους κανόνες με τους οποίους δημιουργήθηκαν οι ετικέτες· **δεν αποδεικνύει** ότι οι προτάσεις είναι σωστές ή αρεστές σε πραγματικούς χρήστες. Η αρχική βαθμολογία της V2, μετατρεπόμενη ενδεικτικά σε κλάσεις, είχε περίπου **72,1% accuracy** στο test set. Η σύγκριση είναι ενδεικτική, γιατί η V2 αρχικά παρήγαγε κατάταξη και όχι ταξινόμηση 0/1/2. Περισσότερα στοιχεία: `ml/models/evaluation.json`.

Για αναπαραγωγή της εκπαίδευσης, μέσα στον φάκελο `ml/`:

```powershell
python -m pip install -r requirements.txt
python train_model.py --data data/synthetic_relevance.csv --out models
python -m unittest -v test_generate_synthetic_data.py test_train_model.py
```

Το `ml/models/trained_model.joblib` περιέχει το εκπαιδευμένο Python μοντέλο (**φόρτωση μόνο από έμπιστη πηγή**). Το `ml/models/decision_tree.json` είναι η φορητή εξαγωγή. Αν γίνει νέα εκπαίδευση, πρέπει να ενημερωθεί και το `ReWear_Flutter/assets/ml/decision_tree.json`.

### Πώς χρησιμοποιεί το Flutter το δέντρο

Το `ReWear_Flutter/lib/recommendation_model.dart` φορτώνει το `assets/ml/decision_tree.json`, επαληθεύει τα χαρακτηριστικά και τη δομή του δέντρου, υπολογίζει τα τέσσερα δυαδικά χαρακτηριστικά κάθε υποψήφιας ιδέας και ακολουθεί **τους κόμβους του εκπαιδευμένου δέντρου** για να προβλέψει κλάση συνάφειας 0, 1 ή 2. Το `main.dart` ταξινομεί τις ιδέες ανά κλάση. Οι ισοβαθμίες επιλύονται με βάση τη δυσκολία, τον χρόνο και ένα σταθερό ID — αυτά είναι κανόνες διεπαφής, **όχι Machine Learning**. Αν αποτύχει η φόρτωση του μοντέλου, η εφαρμογή επιστρέφει ρητά στη βαθμολόγηση της V2 και εμφανίζει σχετική ένδειξη.

Οι γενικές επιλογές `any` για περίσταση και στυλ δεν περιλαμβάνονται στα δεδομένα εκπαίδευσης. Το mockup τις χειρίζεται εξετάζοντας τις επιτρεπόμενες συγκεκριμένες επιλογές και κρατώντας την υψηλότερη προβλεπόμενη κλάση. Αν και οι δύο επιλογές είναι `any`, όλες οι υποψήφιες ιδέες παίρνουν κλάση 2 και η σειρά καθορίζεται από τα δευτερεύοντα κριτήρια. Αυτό είναι **τεκμηριωμένος σχεδιασμός**, όχι εξατομίκευση από το μοντέλο.

### Εκτέλεση του Flutter mockup

Σε Windows, μέσα στον υπάρχοντα φάκελο `ReWear_Flutter` (προσαρμόστε τη διαδρομή εγκατάστασης Flutter αν διαφέρει):

```powershell
C:\src\flutter\bin\flutter.bat pub get
C:\src\flutter\bin\flutter.bat analyze
C:\src\flutter\bin\flutter.bat test
C:\src\flutter\bin\flutter.bat run -d edge
```

Στις **18 Δεκεμβρίου 2026**, η χρήστρια εκτέλεσε αυτές τις εντολές: οι εξαρτήσεις εγκαταστάθηκαν, το `flutter analyze` εμφάνισε **No issues found** μετά τη διόρθωση του import στο test σε `package:rewear_unexpected/recommendation_model.dart`, και το `flutter test` επέστρεψε **6 επιτυχημένους ελέγχους**. Το mockup άνοιξε στον Edge. Στους χειροκίνητους ελέγχους επιβεβαιώθηκαν η σωστή πρώτη πρόταση για **Μικρή πετσέτα → Φεστιβάλ → Streetwear** (υφασμάτινο περικάρπιο), η ενημέρωση για **Μικρή πετσέτα → Φεστιβάλ → Casual** (χωρίς ακριβή αντιστοίχιση), η λειτουργία των αγαπημένων κατά τη χρήση και η αγγλική διεπαφή. Πρόκειται για **ενδεικτικούς ελέγχους** και όχι πλήρη πιστοποίηση διεπαφής ή συμβατότητας. Δεν επιβεβαιώθηκε επιτυχής εκτέλεση `flutter build web`.

Για τους ανεξάρτητους ελέγχους Python, από τη ρίζα του αποθετηρίου:

```powershell
python -m unittest discover -s verification -p "test_*.py" -v
```

Αυτοί ελέγχουν τη συνέπεια καταλόγου, εξαγόμενου μοντέλου και προσομοιωμένης ενσωμάτωσης· **δεν αντικαθιστούν** τα Flutter tests.

### Γνωστά προβλήματα και ενέργειες αντιμετώπισης

1. **Τα αγαπημένα δεν διατηρούνται μετά από επανεκκίνηση στο περιβάλλον όπου έγινε ο έλεγχος.** Κατά τη χρήση εμφανίζονται και αποθηκεύονται προσωρινά. Ο υπάρχων κώδικας ανάγνωσης/εγγραφής `shared_preferences` παραμένει, αλλά δεν διαγνώστηκε ούτε διορθώθηκε η αιτία. Η μόνιμη αποθήκευση δεν θεωρήθηκε απαραίτητη για το συγκεκριμένο mockup. Δεν ισχυριζόμαστε ότι η διατήρηση λειτουργεί. Μελλοντικός έλεγχος: ρυθμίσεις αποθήκευσης browser, ανώνυμη περιήγηση και συνέπεια της διεύθυνσης εκκίνησης.
2. **Ορισμένοι συνδυασμοί περίστασης/στυλ δεν έχουν ακριβή αντιστοίχιση.** Από τους 283 διαθέσιμους πλήρως συγκεκριμένους συνδυασμούς ανά αντικείμενο, οι 165 δεν έχουν ιδέα που να ταιριάζει ταυτόχρονα και στα δύο κριτήρια. Προστέθηκε ενημέρωση στα ελληνικά και στα αγγλικά στις οθόνες επιλογών και αποτελεσμάτων, καθώς και εναλλακτικές ταξινομημένες ιδέες. Οι ενδεικτικές περιπτώσεις ελέγχθηκαν στον Edge.
3. **Δεν έγινε αξιολόγηση με πραγματικές προτιμήσεις χρηστών.** Οι ετικέτες δημιουργήθηκαν με προκαθορισμένους κανόνες, συνεπώς το 100% στο συνθετικό test δεν εκφράζει πραγματική ποιότητα συστάσεων. Υπάρχει διαχωρισμός ανά αντικείμενο, αναφορά ανά κλάση και ρητή σχετική διευκρίνιση. Για πραγματική αξιολόγηση απαιτούνται ανεξάρτητες αξιολογήσεις χρηστών ή ειδικών.
4. **Οι γενικές επιλογές `any` μπορεί να μην δίνουν διαφοροποιημένη κατάταξη.** Ο κανόνας συνδυασμού προβλέψεων μπορεί να οδηγήσει σε ισοβαθμία όλων των ιδεών και τότε καθορίζουν τη σειρά τα δευτερεύοντα κριτήρια. Αυτό τεκμηριώνεται αντί να παρουσιάζεται ως εξατομίκευση.
5. **Δεν επαληθεύτηκε τελική δημοσίευση.** Δεν επιβεβαιώθηκαν νέο production/web build, ενημέρωση του GitHub Pages ή push. Απαιτείται έλεγχος build και διαδικασίας δημοσίευσης πριν δηλωθεί ότι η δημόσια έκδοση ενημερώθηκε.

### Υποβολή μέσω GitHub

Ενσωματώστε τα αρχεία του πακέτου στο υπάρχον repository και διατηρήστε τους αρχικούς φακέλους πλατφορμών και τα υπόλοιπα αρχεία. Ελέγξτε πρώτα `git status` και `git diff` και έπειτα πραγματοποιήστε commit/push στο σωστό repository ή branch. Ενδεικτικό μήνυμα commit: `HW3: integrate trained decision tree recommender and documentation`.

**Η δημιουργία αυτού του ZIP δεν ανεβάζει τίποτα στο GitHub.** Δείτε το `STAGE6_DELIVERY_NOTES.md` για την τελική λίστα ελέγχου.

import Willitharness.ThreeArm

namespace Willitharness

inductive Usage where
  | used
  | unobserved
  | tooFewSessions
  | notObservable
  deriving DecidableEq, Repr

inductive Backing where
  | scriptBacked
  | noScript
  deriving DecidableEq, Repr

inductive Duplication where
  | duplicate
  | unique
  deriving DecidableEq, Repr

inductive Evidence where
  | notTested
  | keepComponent
  | replaceWithPrompt
  | deleteCandidate
  | inconclusive
  | insuranceKeep
  deriving DecidableEq, Repr

inductive Recommendation where
  | keep
  | remove
  | replaceByScript
  | shrink
  | undecided
  deriving DecidableEq, Repr

def Usage.name : Usage → String
  | .used => "Used"
  | .unobserved => "Unobserved"
  | .tooFewSessions => "TooFewSessions"
  | .notObservable => "NotObservable"

def Backing.name : Backing → String
  | .scriptBacked => "ScriptBacked"
  | .noScript => "NoScript"

def Duplication.name : Duplication → String
  | .duplicate => "Duplicate"
  | .unique => "Unique"

def Evidence.name : Evidence → String
  | .notTested => "NotTested"
  | .keepComponent => "KeepComponent"
  | .replaceWithPrompt => "ReplaceWithPrompt"
  | .deleteCandidate => "DeleteCandidate"
  | .inconclusive => "Inconclusive"
  | .insuranceKeep => "InsuranceKeep"

def Recommendation.name : Recommendation → String
  | .keep => "Keep"
  | .remove => "Remove"
  | .replaceByScript => "ReplaceByScript"
  | .shrink => "Shrink"
  | .undecided => "Undecided"

def Evidence.ofArm : ArmVerdict → Evidence
  | .keepComponent => .keepComponent
  | .replaceWithPrompt => .replaceWithPrompt
  | .deleteCandidate => .deleteCandidate
  | .inconclusive => .inconclusive
  | .insuranceKeep => .insuranceKeep

def recommend : Usage → Backing → Duplication → Evidence → Recommendation
  | _, _, _, .deleteCandidate => .remove
  | _, _, _, .replaceWithPrompt => .shrink
  | _, _, _, .keepComponent => .keep
  | _, _, _, .insuranceKeep => .keep
  | _, _, .duplicate, _ => .shrink
  | _, .scriptBacked, _, _ => .replaceByScript
  | .unobserved, _, _, _ => .remove
  | .tooFewSessions, _, _, _ => .undecided
  | .notObservable, _, _, _ => .undecided
  | .used, _, _, _ => .keep

def freeSignal : Usage → Backing → Duplication → Evidence → Bool
  | .used, .noScript, .unique, .notTested => true
  | .used, .noScript, .unique, .inconclusive => true
  | _, _, _, _ => false

def allUsage : List Usage := [.used, .unobserved, .tooFewSessions, .notObservable]
def allBacking : List Backing := [.scriptBacked, .noScript]
def allDuplication : List Duplication := [.duplicate, .unique]
def allEvidence : List Evidence :=
  [.notTested, .keepComponent, .replaceWithPrompt, .deleteCandidate, .inconclusive, .insuranceKeep]

def allRecommendInputs : List (Usage × Backing × Duplication × Evidence) :=
  allUsage.flatMap fun u => allBacking.flatMap fun b => allDuplication.flatMap fun d =>
    allEvidence.map fun e => (u, b, d, e)

theorem RC1_total (u : Usage) (b : Backing) (d : Duplication) (e : Evidence) :
    ∃ r, recommend u b d e = r := ⟨_, rfl⟩

theorem RC1_deterministic (u : Usage) (b : Backing) (d : Duplication) (e : Evidence)
    (r1 r2 : Recommendation)
    (h1 : recommend u b d e = r1) (h2 : recommend u b d e = r2) : r1 = r2 := by
  rw [← h1, ← h2]

theorem RC1_allRecommendInputs_length : allRecommendInputs.length = 96 := by decide

theorem RC1_allRecommendInputs_nodup : allRecommendInputs.Nodup := by decide

theorem RC1_allRecommendInputs_complete (u : Usage) (b : Backing) (d : Duplication) (e : Evidence) :
    (u, b, d, e) ∈ allRecommendInputs := by
  cases u <;> cases b <;> cases d <;> cases e <;> decide

theorem RC2_delete_candidate_removes (u : Usage) (b : Backing) (d : Duplication) :
    recommend u b d .deleteCandidate = .remove := by
  cases u <;> cases b <;> cases d <;> rfl

theorem RC3_replace_with_prompt_shrinks (u : Usage) (b : Backing) (d : Duplication) :
    recommend u b d .replaceWithPrompt = .shrink := by
  cases u <;> cases b <;> cases d <;> rfl

theorem RC4_measured_keep_beats_free_signals (u : Usage) (b : Backing) (d : Duplication)
    (e : Evidence) (h : e = .keepComponent ∨ e = .insuranceKeep) :
    recommend u b d e = .keep := by
  rcases h with rfl | rfl <;> cases u <;> cases b <;> cases d <;> rfl

theorem RC4_script_backed_keep_component_is_keep :
    recommend .used .scriptBacked .unique .keepComponent = .keep := rfl

theorem RC5_duplicate_shrinks_without_measurement (u : Usage) (b : Backing) (e : Evidence)
    (h : e = .notTested ∨ e = .inconclusive) :
    recommend u b .duplicate e = .shrink := by
  rcases h with rfl | rfl <;> cases u <;> cases b <;> rfl

theorem RC5_duplicate_yields_to_measurement (u : Usage) (b : Backing) :
    recommend u b .duplicate .deleteCandidate = .remove ∧
      recommend u b .duplicate .keepComponent = .keep := by
  cases u <;> cases b <;> exact ⟨rfl, rfl⟩

theorem RC6_script_backed_unique_without_measurement (u : Usage) (e : Evidence)
    (h : e = .notTested ∨ e = .inconclusive) :
    recommend u .scriptBacked .unique e = .replaceByScript := by
  rcases h with rfl | rfl <;> cases u <;> rfl

theorem RC6_script_backed_used_is_not_keep :
    recommend .used .scriptBacked .unique .notTested ≠ .keep := by decide

theorem RC7_unobserved_removes_without_other_signal (e : Evidence)
    (h : e = .notTested ∨ e = .inconclusive) :
    recommend .unobserved .noScript .unique e = .remove := by
  rcases h with rfl | rfl <;> rfl

theorem RC7_too_few_sessions_undecided (e : Evidence)
    (h : e = .notTested ∨ e = .inconclusive) :
    recommend .tooFewSessions .noScript .unique e = .undecided := by
  rcases h with rfl | rfl <;> rfl

theorem RC7_not_observable_undecided (e : Evidence)
    (h : e = .notTested ∨ e = .inconclusive) :
    recommend .notObservable .noScript .unique e = .undecided := by
  rcases h with rfl | rfl <;> rfl

theorem RC7_too_few_sessions_never_remove (b : Backing) (d : Duplication) (e : Evidence)
    (h : e ≠ .deleteCandidate) :
    recommend .tooFewSessions b d e ≠ .remove := by
  cases b <;> cases d <;> cases e <;> simp_all [recommend]

theorem RC8_used_keeps_as_free_signal (e : Evidence)
    (h : e = .notTested ∨ e = .inconclusive) :
    recommend .used .noScript .unique e = .keep ∧ freeSignal .used .noScript .unique e = true := by
  rcases h with rfl | rfl <;> exact ⟨rfl, rfl⟩

theorem RC8_free_signal_only_then (u : Usage) (b : Backing) (d : Duplication) (e : Evidence)
    (h : freeSignal u b d e = true) :
    u = .used ∧ b = .noScript ∧ d = .unique ∧ (e = .notTested ∨ e = .inconclusive) := by
  cases u <;> cases b <;> cases d <;> cases e <;> simp_all [freeSignal]

theorem RC8_free_signal_implies_keep (u : Usage) (b : Backing) (d : Duplication) (e : Evidence)
    (h : freeSignal u b d e = true) : recommend u b d e = .keep := by
  cases u <;> cases b <;> cases d <;> cases e <;> simp_all [freeSignal, recommend]

end Willitharness

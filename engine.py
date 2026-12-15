"""Smart Mystery Detective - reasoner bridge (Person 4).
Loads the OWL file, applies the investigator's changes, runs HermiT, and READS the
inferred classes. The app never computes a classification itself."""
import datetime, os
from owlready2 import *

HERE = os.path.dirname(os.path.abspath(__file__))
OWL = os.path.join(HERE, "ontology.owl")
# Priority order (display only): first match is the headline.
PRIORITY = ["HighPriorityForInvestigation", "CandidateForFurtherInvestigation",
            "AccountAssociatedWithAnomaly", "DocumentedInterest",
            "AlibiNeedsVerification", "RoutineAccessOnly", "NoSupportedFlag"]
TYPES = {"Fingerprint", "CCTV", "Statement", "AccessRecord", "FinancialRecord",
         "PurchaseRecord", "CommunicationRecord", "SecurityLog", "SystemReport", "AlibiRecord"}

def _set(ind, name, val):
    prop = getattr(ind.namespace.ontology, name)
    setattr(ind, name, val if FunctionalProperty in prop.is_a else [val])

def _one(ind, name):
    v = getattr(ind, name, None)
    return (v[0] if isinstance(v, list) and v else v) if v != [] else None

def _stub_rules(o):
    """DEV STAND-IN for Person 3's rules (only used if the OWL has no classification
    classes). Mirrors Expected_Results.docx sec. 6. Replace by Person 3's real axioms."""
    with o:
        Pres = o.VerifiedEvidence & o.PresenceEvidence
        class HighPriorityForInvestigation(o.Suspect):
            equivalent_to = [o.Suspect & o.hasMotive.some(o.Motive) & o.linkedTo.min(2, Pres)]
        class CandidateForFurtherInvestigation(o.Suspect):
            equivalent_to = [o.Suspect & o.hasMotive.some(o.Motive) & o.linkedTo.some(Pres)]
        class DocumentedInterest(o.Suspect):
            equivalent_to = [o.Suspect & o.hasMotive.some(o.Motive) &
                             o.linkedTo.some(o.VerifiedEvidence & (o.MotiveEvidence | o.InterestEvidence))]
        class AccountAssociatedWithAnomaly(o.Suspect):
            equivalent_to = [o.Suspect & o.ownsAccount.some(o.Account &
                             Inverse(o.recordedUnder).some(o.VerifiedEvidence & o.AnomalyEvidence))]
        class AlibiNeedsVerification(o.Suspect):
            equivalent_to = [o.Suspect & o.hasAlibi.some(o.Alibi & (o.coversFullPeriod.value(False) |
                             o.supportedBy.some(Not(o.VerifiedEvidence))))]
        class RoutineAccessOnly(o.Suspect):
            equivalent_to = [o.Suspect & o.hasAccess.some(o.Location) &
                             o.linkedTo.some(o.VerifiedEvidence) & Not(o.hasMotive.some(o.Motive))]
        class NoSupportedFlag(o.Suspect):
            equivalent_to = [o.Suspect & Not(HighPriorityForInvestigation | CandidateForFurtherInvestigation |
                             DocumentedInterest | AccountAssociatedWithAnomaly | AlibiNeedsVerification | RoutineAccessOnly)]

def _open_world(o):
    """Person 3's file may contain saved closure axioms (only/max) on suspects. Strip them so edits
    (new links) stay consistent; run() re-closes the world afterwards."""
    for s in o.Suspect.instances():
        s.is_a[:] = [c for c in s.is_a if not (isinstance(c, Restriction) and c.type in (ONLY, MAX))]

def apply_changes(o, changes):
    _open_world(o)
    with o:
        for c in changes:
            if c["op"] == "new":
                cls = getattr(o, c["type"])
                ev = cls(c["id"])
                for k, src in (("evidenceDescription", "description"), ("evidenceStatus", "status"),
                               ("reliabilityLevel", "reliability"), ("evidenceRole", "role")):
                    _set(ev, k, c[src])
                _set(ev, "evidenceDate", datetime.datetime.fromisoformat(c.get("date") or "2026-12-14"))
                case = o[c["case"]]; case.hasEvidence.append(ev)
                if c.get("location"): ev.foundAt = [o[c["location"]]]
                if c.get("person"): o[c["person"]].linkedTo.append(ev)
            elif c["op"] == "set":
                _set(o[c["id"]], c["field"], c["value"])
            elif c["op"] == "link":
                ev = o[c["id"]]
                for s in o.Suspect.instances():
                    if ev in s.linkedTo: s.linkedTo.remove(ev)
                if c["person"]: o[c["person"]].linkedTo.append(ev)

def run(changes=()):
    world = World()
    o = world.get_ontology("file://" + OWL).load()
    stub = o["HighPriorityForInvestigation"] is None
    if stub: _stub_rules(o)
    apply_changes(o, changes)
    with o:
        AllDifferent(list(o.individuals()))
        for s in o.Suspect.instances(): close_world(s)   # open-world fix for "no motive" etc.
        sync_reasoner_hermit(world, infer_property_values=False, debug=0)
    return o, stub

def name(x): return x.name

def snapshot(changes=()):
    o, stub = run(changes)
    ev_of = {}
    for s in o.Suspect.instances():
        for e in s.linkedTo: ev_of.setdefault(e.name, []).append(s.name)
    def ev(e):
        cls = [c.name for c in e.is_a if c.name in TYPES]
        return dict(id=e.name, type=cls[0] if cls else "Evidence", description=_one(e, "evidenceDescription"),
                    status=_one(e, "evidenceStatus"), reliability=_one(e, "reliabilityLevel"),
                    role=_one(e, "evidenceRole"), date=str(_one(e, "evidenceDate"))[:10],
                    location=[l.name for l in e.foundAt], account=[a.name for a in e.recordedUnder],
                    persons=ev_of.get(e.name, []),
                    counted=isinstance(e, o.VerifiedEvidence),           # inferred by reasoner
                    presence=isinstance(e, o.PresenceEvidence))
    people = []
    for p in sorted(o.Person.instances(), key=lambda x: x.name):
        d = dict(id=p.name, name=_one(p, "personName"), role=_one(p, "personRole"),
                 background=_one(p, "background"), kind="Suspect" if isinstance(p, o.Suspect) else "Witness",
                 cases=[c.name for c in p.involvedIn] if hasattr(p, "involvedIn") else [])
        if d["kind"] == "Suspect":
            cl = {c.name for c in p.is_a if hasattr(c, "name")} | {c.name for c in p.INDIRECT_is_a if hasattr(c, "name")}
            found = [c for c in PRIORITY if c in cl]
            d.update(classes=found, headline=found[0] if found else "NoSupportedFlag",
                     evidence=[e.name for e in p.linkedTo], motive=[m.name for m in p.hasMotive],
                     account=[a.name for a in p.ownsAccount], access=[l.name for l in p.hasAccess],
                     alibi=[a.name for a in p.hasAlibi])
        people.append(d)
    cases = [dict(id=c.name, name=_one(c, "caseName"), type=_one(c, "crimeType"), item=_one(c, "stolenItem"),
                  context=_one(c, "caseContext"), date=str(_one(c, "incidentDate"))[:10], status=_one(c, "caseStatus"),
                  suspects=[x.name for x in c.hasSuspect], witnesses=[x.name for x in c.hasWitness],
                  evidence=[x.name for x in c.hasEvidence]) for c in sorted(o.Case.instances(), key=lambda x: x.name)]
    locs = [dict(id=l.name, name=_one(l, "locationName")) for l in o.Location.instances()]
    return dict(cases=cases, people=people, evidence=sorted([ev(e) for e in o.Evidence.instances()], key=lambda x: x["id"]),
                locations=locs, rules="stub" if stub else "ontology", changes=list(changes))

"""Unit tests written by the same AI tool that wrote both versions, before any test-set result was seen.
Made-up sentences; expected answers come from RULE-BEHAVIOUR-rev1.txt, not from a registry."""
import sys, importlib
CASES=[('A total of 120 patients were randomized to drug or placebo.',120),
('We enrolled 45 adults with asthma.',45),
('Sixty patients were randomly assigned to two groups.',60),
('One hundred twenty-four participants were recruited.',124),
('Between May 2017 and June 2018, 1,183 participants were enrolled.',1183),
('Patients with stroke were studied. Outcomes improved by 35%.',None),
('The study included 88 women with anaemia.',88),
('A trial was conducted in 75 patients with knee pain.',75),
('Pain fell in 30 patients in the drug group and 28 patients in the placebo group.',None),
('Children (n = 52) were studied at one clinic.',52),
('Patients received drug (n = 40) or placebo (n = 41).',None),
('<h4>Results</h4>In total, 300 infants were randomised; 280 infants completed the trial.',300),
('80 patients were enrolled at site one and 90 patients were enrolled at site two.',None),
('Of 210 people screened, 150 participants were randomised.',150)]
for v in ('enrol_rule_v1','enrol_rule_v2'):
    m=importlib.import_module(v); bad=[]
    for t,want in CASES:
        got=m.read(t)
        if got[0]!=want: bad.append((t,want,got))
    print(v,'unit tests passed',len(CASES)-len(bad),'of',len(CASES))
    for b in bad: print('   ',b)

"""Unit tests: python -m unittest -v tests.test_evidence_guard"""
import unittest
from medical_rag.evidence_guard import select_context_consistent_evidence as select


def ev(id, page, sec, text, title="", rank=1):
    return {"chunk_id":id,"page":page,"section_id":sec,"section_title":title,
            "text":text,"source_id":"aha-acc-chest-pain-2021",
            "source":"aha_acc_chest_pain_2021.pdf",
            "source_url":"https://doi.org/10.1161/CIR.0000000000001029",
            "rank":rank,"retrieval_rank":rank,"rerank_score":8.2}

GOOD_HIGH="4.1.3. High-Risk Patients With Acute Chest Pain. Invasive coronary angiography is recommended for high-risk acute chest pain with suspected ACS."
GOOD_COR="3.1.1. Coronary Computed Tomography Angiography. CCTA can visualize coronary artery stenosis and atherosclerotic plaque."
GOOD_AOR="4.2.1. Acute Chest Pain With Suspected Acute Aortic Syndrome. CT angiography of chest abdomen and pelvis evaluates aortic dissection."

class EvidenceGuardTests(unittest.TestCase):
    def test_high_risk_blocks_abstract_and_intermediate(self):
        q="What is the recommended invasive evaluation for high-risk patients presenting with acute chest pain?"
        items=[ev("direct",31,"4.1.3",GOOD_HIGH, "High-Risk Patients With Acute Chest Pain"),
               ev("abstract",1,None,"AIM: This clinical practice guideline for the evaluation and diagnosis of chest pain. METHODS: We reviewed published evidence.",rank=2),
               ev("intermediate",26,"4.1.2","Intermediate-risk chest pain patients should undergo TTE and observation assessment.", "Intermediate-Risk Patients With Acute Chest Pain", rank=3)]
        result=select(q,items)
        self.assertEqual([x['chunk_id'] for x in result['evidence']],["direct"])
        self.assertEqual(result['status'],"partial")
        self.assertEqual([x['reason'] for x in result['rejected']], ["abstract_not_specific_clinical_evidence","intermediate_risk_for_high_risk_question"])
        self.assertEqual(result['evidence'][0]['rerank_score'],8.2)
        self.assertEqual(result['clinical_validation'],"NOT_PERFORMED")

    def test_looks_beyond_initial_top_three(self):
        q="What is recommended for high-risk patients with acute chest pain?"
        items=[ev("direct",31,"4.1.3",GOOD_HIGH, "High-Risk Patients With Acute Chest Pain"),
               ev("bad",26,"4.1.2","Intermediate risk in acute chest pain", "Intermediate-Risk Patients With Acute Chest Pain"),
               ev("other",1,None,"AIM: This is a general guideline. METHODS: Study evaluation of chest pain."),
               ev("good2",31,"4.1.3",GOOD_HIGH, "High-Risk Patients With Acute Chest Pain",rank=4)]
        out=select(q, items,2)
        self.assertEqual([x['chunk_id'] for x in out['evidence']], ['direct','good2'])
        self.assertEqual(out['evidence'][1]['rerank_rank'],4)
        self.assertEqual(out['evidence'][1]['rank'],2)

    def test_coronary_cta_vs_aortic_cta(self):
        q="When is coronary CT angiography appropriate for chest pain?"
        aortic=ev('aortic',34,'4.2.1',GOOD_AOR,'Acute Chest Pain With Suspected Acute Aortic Syndrome')
        coronary=ev('coronary',18,'3.1.1',GOOD_COR,'Coronary Computed Tomography Angiography')
        out=select(q,[aortic,coronary],2)
        self.assertEqual([x['chunk_id'] for x in out['evidence']],['coronary'])
        self.assertEqual(out['rejected'][0]['reason'],'aortic_cta_not_coronary_cta')

    def test_comparative_cta_requires_both(self):
        q='How does coronary CT angiography differ from CT angiography used for suspected aortic dissection?'
        aortic=ev('aortic',34,'4.2.1',GOOD_AOR,'Acute Chest Pain With Suspected Acute Aortic Syndrome',rank=4)
        coronary=ev('coronary',18,'3.1.1',GOOD_COR,'Coronary Computed Tomography Angiography')
        coronary2=ev('coronary2',29,'4.1.2.1','CCTA assesses coronary atherosclerotic plaque and coronary artery stenosis during clinical evaluation.',rank=2)
        out=select(q,[coronary,coronary2,aortic],top_k=2)
        self.assertEqual({e['chunk_id'] for e in out['evidence']},{'coronary','aortic'})
        self.assertEqual(out['coverage'],{'coronary':True,'aortic':True})

    def test_comparative_cta_warns_missing_aortic(self):
        q='How does coronary CT angiography differ from CT angiography used for suspected aortic dissection?'
        out=select(q,[ev('coronary',18,'3.1.1',GOOD_COR,'Coronary Computed Tomography Angiography')],top_k=2)
        self.assertIn('incomplete_coronary_vs_aortic_cta_coverage',out['warnings'])

    def test_no_known_cad_blocks_known_section(self):
        q='How are intermediate-risk patients with acute chest pain and no known CAD evaluated?'
        wrong=ev('wrong',29,'4.1.2.2','For intermediate-risk patients with acute chest pain and known nonobstructive CAD, CCTA assesses plaque.', 'Intermediate-Risk Patients With Acute Chest Pain')
        right=ev('right',27,'4.1.2.1','For intermediate-risk patients with acute chest pain and no known CAD, CCTA or stress imaging is appropriate.', 'Intermediate-Risk Patients With Acute Chest Pain')
        out=select(q,[wrong,right])
        self.assertEqual([x['chunk_id'] for x in out['evidence']],['right'])

    def test_known_cad_blocks_no_known_section(self):
        q='How should acute chest pain with known CAD be evaluated?'
        a=ev('wrong',27,'4.1.2.1','For acute intermediate-risk patients with no known CAD, testing is appropriate.', 'Intermediate-Risk Patients With Acute Chest Pain')
        b=ev('right',28,'4.1.2.2','For patients with known CAD new or worsening symptoms require review of treatment.', 'Intermediate-Risk Patients With Acute Chest Pain')
        out=select(q,[a,b])
        self.assertEqual([x['chunk_id'] for x in out['evidence']],['right'])

    def test_metadata_error_flagged(self):
        v=ev('ok',31,'4.1.3',GOOD_HIGH,'High-Risk Patients With Acute Chest Pain')
        v['page']=0
        out=select('High-risk patients with acute chest pain', [v])
        self.assertEqual(out['status'],'insufficient')
        self.assertEqual(out['rejected'][0]['reason'],'invalid_page')

    def test_no_known_figure9_metadata_exception(self):
        q='How are intermediate-risk patients with acute chest pain and no known coronary artery disease evaluated?'
        v=ev('fig9',29,'4.1.2.2','Figure 9. Evaluation Algorithm for Patients With Suspected ACS at Intermediate Risk With No Known CAD. CCTA or stress testing may be selected.', 'Intermediate-Risk Patients With Acute Chest Pain')
        out=select(q,[v],top_k=1)
        self.assertEqual(out['evidence'][0]['chunk_id'],'fig9')

    def test_no_mutation(self):
        v=ev('ok',31,'4.1.3',GOOD_HIGH,'High-Risk Patients With Acute Chest Pain')
        out=select('High-risk patients with acute chest pain',[v],top_k=1)
        self.assertEqual(v['rank'],1)
        self.assertNotIn('rerank_rank',v)
        self.assertEqual(out['evidence'][0]['rank'],1)

    def test_reject_empty_query(self):
        with self.assertRaises(ValueError):
            select('',[])

if __name__=='__main__':
    unittest.main()

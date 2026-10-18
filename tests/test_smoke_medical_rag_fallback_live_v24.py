"""Offline tests for the Step 232 result checker (no real Qdrant/model)."""
import unittest
from scripts.smoke_medical_rag_fallback_live_v24 import verify_result


def result(mode='medcpt'):
    medcpt = mode == 'medcpt'
    return {
        'mode': mode,
        'degraded': not medcpt,
        'clinical_validation': 'NOT_PERFORMED',
        'medical_answer_authorized': False,
        'requires_clinical_review': True,
        'status': 'candidate_set',
        'candidate_count': 20,
        'evidence': [
            {
                'rank': i, 'page': i+10, 'section_id': '4.1.3',
                'source': 'a.pdf', 'source_id': 'a',
                'source_url': 'https://doi.org/test',
                'chunk_id': f'chunk{i}', 'text': 'Guideline evidence text.',
                'reranker_model': 'ncbi/MedCPT-Cross-Encoder' if medcpt else None,
                'rerank_score': 1.1 if medcpt else None,
            } for i in range(1,4)
        ],
        'warnings': [] if medcpt else ['medcpt_unavailable:RuntimeError'],
    }


class Step232CheckerTests(unittest.TestCase):
    def test_normal(self):
        verify_result(result('medcpt'), expected_mode='medcpt')

    def test_fallback(self):
        verify_result(result('hybrid_fallback'), expected_mode='hybrid_fallback')

    def test_unsafe_authorization_is_rejected(self):
        r = result()
        r['medical_answer_authorized'] = True
        with self.assertRaises(AssertionError):
            verify_result(r, expected_mode='medcpt')

    def test_wrong_high_risk_context_is_rejected(self):
        r = result()
        r['evidence'][0]['section_id'] = '4.1.2'
        with self.assertRaises(AssertionError):
            verify_result(r, expected_mode='medcpt')

    def test_fallback_must_warn(self):
        r = result('hybrid_fallback')
        r['warnings'] = []
        with self.assertRaises(AssertionError):
            verify_result(r, expected_mode='hybrid_fallback')

    def test_duplicate_ids_rejected(self):
        r = result()
        r['evidence'][1]['chunk_id'] = r['evidence'][0]['chunk_id']
        with self.assertRaises(AssertionError):
            verify_result(r, expected_mode='medcpt')


if __name__ == '__main__':
    unittest.main()

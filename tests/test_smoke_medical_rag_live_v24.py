"""No Qdrant/model dependencies required; verifies orchestration of live smoke test."""
import unittest
from scripts.smoke_medical_rag_live_v24 import run_case


def evidence(i):
    return dict(
        chunk_id=f'chunk{i}', text='Medical guideline recommendation text ' * 4,
        source_id='aha', source='guideline.pdf', source_url='https://doi.org/10/test',
        page=i+1, section_id='4.1.3', rank=i + 1,
    )


class LiveSmokeOrchestrationTests(unittest.TestCase):
    def test_uses_v24_retrieval_and_reranks_all_candidates_before_guard(self):
        calls = []
        candidates = [evidence(i) for i in range(5)]
        def retrieve(**kw):
            calls.append(('hybrid', kw))
            return candidates
        def rerank(**kw):
            calls.append(('medcpt', kw))
            return [{**ev, 'rerank_score': 10.0 - i,
                     'reranker_model': 'ncbi/MedCPT-Cross-Encoder',
                     'retrieval_rank': ev['rank'], 'rank': i + 1}
                    for i, ev in enumerate(kw['evidence'])]
        def guard(**kw):
            calls.append(('guard', kw))
            chosen = kw['ranked_evidence'][1:4]
            return {'evidence': chosen, 'status': 'candidate_set',
                    'rejected': [], 'warnings': [], 'coverage': {},
                    'clinical_validation': 'NOT_PERFORMED'}
        result = run_case(
            'Q14', 'How to evaluate high-risk acute chest pain?', client=object(),
            collection_name='v24', retriever=retrieve, reranker=rerank,
            evidence_guard=guard,
        )
        self.assertEqual([x[0] for x in calls], ['hybrid', 'medcpt', 'guard'])
        self.assertEqual(calls[0][1]['collection_name'], 'v24')
        self.assertTrue(calls[0][1]['clinical_only'])
        self.assertEqual(calls[0][1]['top_k'], 20)
        self.assertEqual(calls[0][1]['candidate_limit'], 40)
        self.assertEqual(calls[1][1]['top_k'], 5)
        self.assertEqual(len(calls[2][1]['ranked_evidence']), 5)
        self.assertEqual(calls[2][1]['top_k'], 3)
        self.assertEqual([x['chunk_id'] for x in result['guarded_top3']],
                         ['chunk1', 'chunk2', 'chunk3'])
        self.assertEqual(result['candidate_count'], 5)
        self.assertEqual(result['guard_status'], 'candidate_set')

    def test_fails_on_missing_metadata_before_model_call(self):
        bad = evidence(0)
        del bad['source_url']
        with self.assertRaisesRegex(RuntimeError, 'missing source/citation metadata'):
            run_case('Q14', 'test', client=None, collection_name='v24',
                     retriever=lambda **kw: [bad],
                     reranker=lambda **kw: self.fail('should not rerank'),
                     evidence_guard=lambda **kw: self.fail('should not guard'))

    def test_fails_if_reranker_truncates_to_three(self):
        with self.assertRaisesRegex(RuntimeError, 'entire candidate pool'):
            run_case('Q14', 'test', client=None, collection_name='v24',
                     retriever=lambda **kw: [evidence(i) for i in range(5)],
                     reranker=lambda **kw: [evidence(i) for i in range(3)],
                     evidence_guard=lambda **kw: self.fail('should not guard'))

    def test_fails_if_guard_invents_evidence(self):
        def rerank(**kw):
            return [{**x, 'reranker_model':'ncbi/MedCPT-Cross-Encoder'} for x in kw['evidence']]
        with self.assertRaisesRegex(RuntimeError, 'invented an evidence chunk'):
            run_case('Q14', 'test', client=None, collection_name='v24',
                     retriever=lambda **kw: [evidence(0)], reranker=rerank,
                     evidence_guard=lambda **kw: {
                         'evidence': [{**evidence(99), 'reranker_model': 'ncbi/MedCPT-Cross-Encoder'}],
                         'clinical_validation': 'NOT_PERFORMED',
                     })

    def test_no_silent_fallback_when_medcpt_fails(self):
        def rerank(**kw):
            raise RuntimeError('MedCPT model failed')
        with self.assertRaisesRegex(RuntimeError, 'MedCPT model failed'):
            run_case('Q14','test',client=None,collection_name='v24',
                     retriever=lambda **kw:[evidence(0)],reranker=rerank,
                     evidence_guard=lambda **kw:self.fail('should not guard'))


if __name__ == '__main__':
    unittest.main()

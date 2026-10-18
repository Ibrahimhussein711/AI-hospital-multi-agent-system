"""Offline production-orchestration tests. No Qdrant, model loading, or network."""
import unittest
from medical_rag.pipeline_v24 import (
    PipelineSafetyError, run_pipeline_with_dependencies,
)


def item(n: int, *, section='4.1.3') -> dict:
    return {
        'chunk_id': f'chunk_{n}', 'text': 'Clinical guideline evidence for acute chest pain ' * 3,
        'source_id': 'aha', 'source': 'guideline.pdf',
        'source_url': 'https://doi.org/10/example', 'page': n + 1,
        'section_id': section, 'rank': n + 1, 'fusion_score': 0.2,
    }


def rerank(**kwargs) -> list[dict]:
    return [{**x, 'rank': i, 'retrieval_rank': x['rank'],
             'reranker_model': 'ncbi/MedCPT-Cross-Encoder',
             'rerank_score': float(100 - i)}
            for i, x in enumerate(reversed(kwargs['evidence']), start=1)]


def guard(**kwargs) -> dict:
    output = [{**x, 'rerank_rank': x['rank'], 'rank': i}
              for i, x in enumerate(kwargs['ranked_evidence'][:kwargs['top_k']], start=1)]
    return {'evidence': output, 'rejected': [], 'warnings': [], 'coverage': {},
            'status': 'candidate_set' if len(output) == kwargs['top_k']
                     else ('insufficient' if not output else 'partial'),
            'clinical_validation': 'NOT_PERFORMED'}


class PipelineV24Tests(unittest.TestCase):
    def run_pipeline(self, candidates=None, **overrides):
        candidates = [item(i) for i in range(5)] if candidates is None else candidates
        kwargs = dict(
            query='What is the invasive evaluation for high-risk acute chest pain?',
            client=object(), collection_name='test_v24',
            retriever=lambda **kw: candidates,
            reranker=rerank, evidence_guard=guard,
        )
        kwargs.update(overrides)
        return run_pipeline_with_dependencies(**kwargs)

    def test_normal_medcpt_output(self):
        result = self.run_pipeline()
        self.assertEqual(result['mode'], 'medcpt')
        self.assertFalse(result['degraded'])
        self.assertEqual([x['chunk_id'] for x in result['evidence']],
                         ['chunk_4', 'chunk_3', 'chunk_2'])
        self.assertFalse(result['medical_answer_authorized'])
        self.assertEqual(result['clinical_validation'], 'NOT_PERFORMED')

    def test_receives_all_candidates_before_guard(self):
        calls = []
        def spy_retrieve(**kw):
            calls.append(('retrieve', kw))
            return [item(i) for i in range(5)]
        def spy_rerank(**kw):
            calls.append(('rerank', kw))
            return rerank(**kw)
        def spy_guard(**kw):
            calls.append(('guard', kw))
            return guard(**kw)
        self.run_pipeline(retriever=spy_retrieve, reranker=spy_rerank,
                          evidence_guard=spy_guard)
        self.assertEqual([x[0] for x in calls], ['retrieve', 'rerank', 'guard'])
        self.assertEqual(calls[0][1]['top_k'], 20)
        self.assertEqual(calls[0][1]['candidate_limit'], 40)
        self.assertTrue(calls[0][1]['clinical_only'])
        self.assertEqual(calls[0][1]['collection_name'], 'test_v24')
        self.assertEqual(calls[1][1]['top_k'], 5)
        self.assertEqual(len(calls[2][1]['ranked_evidence']), 5)

    def test_model_failure_uses_guarded_hybrid_only(self):
        calls = []
        def dead_model(**kw):
            raise RuntimeError('model unavailable')
        def spy_guard(**kw):
            calls.append(kw)
            return guard(**kw)
        result = self.run_pipeline(reranker=dead_model, evidence_guard=spy_guard)
        self.assertTrue(result['degraded'])
        self.assertEqual(result['mode'], 'hybrid_fallback')
        self.assertEqual([x['chunk_id'] for x in result['evidence']],
                         ['chunk_0', 'chunk_1', 'chunk_2'])
        self.assertIsNone(result['evidence'][0]['rerank_score'])
        self.assertIn('medcpt_unavailable:RuntimeError', result['warnings'])
        self.assertEqual(len(calls[0]['ranked_evidence']), 5)
        self.assertFalse(result['medical_answer_authorized'])

    def test_invalid_model_length_falls_back(self):
        result = self.run_pipeline(reranker=lambda **kw: rerank(**kw)[:2])
        self.assertTrue(result['degraded'])
        self.assertEqual(result['evidence'][0]['chunk_id'], 'chunk_0')

    def test_model_duplicate_falls_back(self):
        def bad(**kw):
            answer = rerank(**kw)
            answer[1]['chunk_id'] = answer[0]['chunk_id']
            return answer
        self.assertTrue(self.run_pipeline(reranker=bad)['degraded'])

    def test_model_metadata_modification_falls_back(self):
        def bad(**kw):
            answer = rerank(**kw)
            answer[0]['page'] = 999
            return answer
        self.assertTrue(self.run_pipeline(reranker=bad)['degraded'])

    def test_guard_crash_fails_closed_even_after_fallback(self):
        with self.assertRaisesRegex(PipelineSafetyError, 'Evidence Guard failed'):
            self.run_pipeline(reranker=lambda **kw: 1/0,
                              evidence_guard=lambda **kw: 1/0)

    def test_guard_invented_chunk_fails_closed(self):
        def fake_guard(**kw):
            result = guard(**kw)
            result['evidence'][0]['chunk_id'] = 'invented'
            return result
        with self.assertRaisesRegex(PipelineSafetyError, 'unknown or altered'):
            self.run_pipeline(evidence_guard=fake_guard)

    def test_retrieval_error_never_falls_back_to_empty_or_old_results(self):
        with self.assertRaisesRegex(RuntimeError, 'database disconnected'):
            self.run_pipeline(retriever=lambda **kw: (_ for _ in ()).throw(
                RuntimeError('database disconnected')))

    def test_invalid_retrieval_evidence_never_calls_medcpt(self):
        bad = item(0)
        del bad['source_url']
        with self.assertRaises(PipelineSafetyError):
            self.run_pipeline(candidates=[bad],
                              reranker=lambda **kw: self.fail('called model'))

    def test_no_candidates_not_model_failure(self):
        result = self.run_pipeline(candidates=[],
                                   reranker=lambda **kw: self.fail('called model'))
        self.assertEqual(result['status'], 'insufficient')
        self.assertEqual(result['evidence'], [])
        self.assertFalse(result['medical_answer_authorized'])

    def test_guard_partial_is_honored(self):
        def partial(**kw):
            result = guard(**kw)
            result['evidence'] = result['evidence'][:1]
            result['status'] = 'partial'
            result['warnings'] = ['fewer_than_requested_context_consistent_candidates']
            return result
        result = self.run_pipeline(evidence_guard=partial)
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(len(result['evidence']), 1)
        self.assertTrue(result['requires_clinical_review'])

    def test_incomplete_coverage_flagged(self):
        def not_covered(**kw):
            result = guard(**kw)
            result['coverage'] = {'aortic': True, 'coronary': False}
            return result
        result = self.run_pipeline(evidence_guard=not_covered)
        self.assertIn('incomplete_required_topic_coverage', result['warnings'])
        self.assertFalse(result['medical_answer_authorized'])

    def test_empty_query_fails_pre_retrieval(self):
        with self.assertRaises(ValueError):
            self.run_pipeline(query='  ', retriever=lambda **kw: self.fail('retrieve'))

    def test_invalid_top_k(self):
        with self.assertRaises(ValueError):
            self.run_pipeline(top_k=True)
        with self.assertRaises(ValueError):
            self.run_pipeline(top_k=21)

    def test_unexpected_clinical_validation_flag_fails(self):
        def bad_guard(**kw):
            result = guard(**kw)
            result['clinical_validation'] = 'VALIDATED'
            return result
        with self.assertRaises(PipelineSafetyError):
            self.run_pipeline(evidence_guard=bad_guard)

    def test_bad_rerank_rank_falls_back(self):
        def bad_model(**kw):
            answer = rerank(**kw)
            answer[0]['rank'] = 99
            return answer
        result = self.run_pipeline(reranker=bad_model)
        self.assertTrue(result['degraded'])

    def test_real_guard_blocks_intermediate_when_high_risk_and_fallback(self):
        from medical_rag.evidence_guard import select_context_consistent_evidence
        wrong = item(0, section='4.1.2')
        right = item(1, section='4.1.3')
        supporting = item(2, section='4.1')
        result = self.run_pipeline(
            candidates=[wrong, right, supporting],
            reranker=lambda **kw: (_ for _ in ()).throw(OSError('no model')),
            evidence_guard=select_context_consistent_evidence,
        )
        self.assertEqual(result['mode'], 'hybrid_fallback')
        self.assertEqual([x['chunk_id'] for x in result['evidence']],
                         ['chunk_1', 'chunk_2'])
        self.assertEqual(result['status'], 'partial')
        self.assertTrue(any(x['reason'] == 'intermediate_risk_for_high_risk_question'
                            for x in result['rejected']))

    def test_real_guard_blocks_aortic_cta_for_coronary_query(self):
        from medical_rag.evidence_guard import select_context_consistent_evidence
        aortic = item(0, section='4.2.1')
        coronary = item(1, section='3.1.1')
        result = self.run_pipeline(
            query='When is coronary CT angiography appropriate?',
            candidates=[aortic, coronary],
            reranker=lambda **kw: (_ for _ in ()).throw(OSError('no model')),
            evidence_guard=select_context_consistent_evidence,
        )
        self.assertEqual([x['chunk_id'] for x in result['evidence']], ['chunk_1'])
        self.assertTrue(result['degraded'])
        self.assertTrue(result['requires_clinical_review'])


if __name__ == '__main__':
    unittest.main()

import { useEffect, useRef, useState } from 'react';
import { api } from '../api/client';
import type { CaseDetail } from '../api/types';
import { isFinal } from '../lib/states';
import { useApp } from './AppContext';

/** Fetches a case, reacting to run events and polling while a worker may still update it. */
export function useCaseDetail(caseId: string | null | undefined) {
  const { caseVersion } = useApp();
  const [detail, setDetail] = useState<CaseDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const detailRef = useRef<CaseDetail | null>(null);
  useEffect(() => {
    if (!caseId) {
      detailRef.current = null;
      setDetail(null);
      setError(null);
      return;
    }
    let alive = true;
    detailRef.current = null;

    const refresh = async () => {
      try {
        const d = await api.getCase(caseId);
        if (!alive || d.case.case_id !== caseId) return;
        detailRef.current = d;
        setDetail(d);
        setError(null);
      } catch (e: unknown) {
        if (alive) setError(e instanceof Error ? e.message : 'Could not load the case');
      }
    };

    void refresh();
    const timer = window.setInterval(() => {
      if (!detailRef.current || !isFinal(detailRef.current.case.state)) void refresh();
    }, 3000);
    return () => { alive = false; window.clearInterval(timer); };
  }, [caseId, caseVersion]);
  return { detail: detail && detail.case.case_id === caseId ? detail : null, error };
}

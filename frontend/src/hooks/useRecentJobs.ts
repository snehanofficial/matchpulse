import { useState, useEffect, useCallback } from 'react'
import type { JobStatus, StoredJobItem } from '../types'

const STORAGE_KEY = 'matchpulse_recent_jobs'

export function useRecentJobs() {
  const [jobs, setJobs] = useState<StoredJobItem[]>(() => {
    try {
      const stored = localStorage.getItem(STORAGE_KEY)
      if (stored) {
        return JSON.parse(stored) as StoredJobItem[]
      }
    } catch {
      // Ignore JSON parse errors
    }
    return []
  })

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(jobs))
    } catch {
      // Ignore storage errors
    }
  }, [jobs])

  const addJob = useCallback((job: Omit<StoredJobItem, 'created_at'> & { created_at?: string }) => {
    const item: StoredJobItem = {
      ...job,
      created_at: job.created_at || new Date().toISOString(),
    }
    setJobs((prev) => [item, ...prev.filter((j) => j.job_id !== item.job_id)].slice(0, 20))
  }, [])

  const updateJobStatus = useCallback((jobId: string, status: JobStatus, stage?: string, progress?: number) => {
    setJobs((prev) =>
      prev.map((j) => {
        if (j.job_id === jobId) {
          return {
            ...j,
            status,
            stage: stage ?? j.stage,
            progress: progress ?? j.progress,
          }
        }
        return j
      })
    )
  }, [])

  const removeJob = useCallback((jobId: string) => {
    setJobs((prev) => prev.filter((j) => j.job_id !== jobId))
  }, [])

  const clearJobs = useCallback(() => {
    setJobs([])
  }, [])

  return {
    jobs,
    addJob,
    updateJobStatus,
    removeJob,
    clearJobs,
  }
}

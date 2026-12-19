//! Zero-dependency persistent scoped thread pool for ISOR Rewrite native Rust core.
//!
//! Eliminates Windows `CreateThread` overhead (~7 ms per TCN seed) by keeping up to 7
//! background worker threads asleep on a `Condvar` (0% CPU when idle) while the calling
//! thread participates as worker 0 with lock-free `AtomicUsize` work stealing.
//! Re-entrant / concurrent callers degrade gracefully to inline execution (zero deadlocks).

use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Condvar, Mutex, OnceLock};
use std::thread;

#[derive(Clone, Copy)]
pub(crate) struct SyncPtr<T>(*mut T);
unsafe impl<T> Send for SyncPtr<T> {}
unsafe impl<T> Sync for SyncPtr<T> {}
impl<T> SyncPtr<T> {
    #[inline]
    pub(crate) fn new(p: *mut T) -> Self { Self(p) }
    #[inline]
    pub(crate) fn ptr(&self) -> *mut T { self.0 }
}

#[derive(Clone, Copy)]
struct Job {
    func: fn(*const (), usize),
    ctx: *const (),
    n_tasks: usize,
    active_bg: usize,
}

// SAFETY: `Job` only lives during `parallel_for` while the caller holds `dispatch_lock`
// and waits for all `active_bg` workers to complete before returning.
unsafe impl Send for Job {}
unsafe impl Sync for Job {}

struct PoolState {
    generation: u64,
    job: Option<Job>,
}

struct Shared {
    state: Mutex<PoolState>,
    cv_work: Condvar,
    cv_done: Condvar,
    next_task: AtomicUsize,
    remaining_bg: AtomicUsize,
}

struct ThreadPool {
    n_bg: usize,
    dispatch_lock: Mutex<()>,
    shared: Arc<Shared>,
}

static GLOBAL_POOL: OnceLock<ThreadPool> = OnceLock::new();

fn get_pool() -> &'static ThreadPool {
    GLOBAL_POOL.get_or_init(|| {
        let total = thread::available_parallelism().map(|n| n.get()).unwrap_or(1).min(8).max(1);
        let n_bg = total.saturating_sub(1);
        let shared = Arc::new(Shared {
            state: Mutex::new(PoolState { generation: 0, job: None }),
            cv_work: Condvar::new(),
            cv_done: Condvar::new(),
            next_task: AtomicUsize::new(0),
            remaining_bg: AtomicUsize::new(0),
        });
        for wid in 0..n_bg {
            let sh = Arc::clone(&shared);
            let _ = thread::Builder::new()
                .name(format!("isor-worker-{}", wid))
                .spawn(move || {
                    let mut my_gen = 0u64;
                    loop {
                        let job_opt = {
                            let mut g = sh.state.lock().unwrap();
                            while g.generation == my_gen {
                                g = sh.cv_work.wait(g).unwrap();
                            }
                            my_gen = g.generation;
                            g.job
                        };
                        if let Some(job) = job_opt {
                            if wid < job.active_bg {
                                loop {
                                    let idx = sh.next_task.fetch_add(1, Ordering::Relaxed);
                                    if idx >= job.n_tasks {
                                        break;
                                    }
                                    (job.func)(job.ctx, idx);
                                }
                                if sh.remaining_bg.fetch_sub(1, Ordering::AcqRel) == 1 {
                                    let _g = sh.state.lock().unwrap();
                                    sh.cv_done.notify_one();
                                }
                            }
                        }
                    }
                });
        }
        ThreadPool {
            n_bg,
            dispatch_lock: Mutex::new(()),
            shared,
        }
    })
}

/// Execute `f(0..n_tasks)` in parallel across up to `max_threads` threads (including caller).
/// Uses zero-spawn-overhead persistent workers with work stealing; falls back to inline if busy.
pub(crate) fn parallel_for<F>(n_tasks: usize, max_threads: usize, f: F)
where
    F: Fn(usize) + Sync,
{
    if n_tasks <= 1 || max_threads <= 1 {
        for i in 0..n_tasks {
            f(i);
        }
        return;
    }
    let pool = get_pool();
    if pool.n_bg == 0 {
        for i in 0..n_tasks {
            f(i);
        }
        return;
    }
    let Ok(_dispatch_guard) = pool.dispatch_lock.try_lock() else {
        for i in 0..n_tasks {
            f(i);
        }
        return;
    };

    let want_total = max_threads.min(n_tasks).min(pool.n_bg + 1);
    let active_bg = want_total.saturating_sub(1);
    if active_bg == 0 {
        for i in 0..n_tasks {
            f(i);
        }
        return;
    }

    fn trampoline<F: Fn(usize) + Sync>(ctx: *const (), idx: usize) {
        let f_ref = unsafe { &*(ctx as *const F) };
        f_ref(idx);
    }

    let sh = &pool.shared;
    sh.next_task.store(0, Ordering::Relaxed);
    sh.remaining_bg.store(active_bg, Ordering::Relaxed);

    {
        let mut g = sh.state.lock().unwrap();
        g.job = Some(Job {
            func: trampoline::<F>,
            ctx: (&f as *const F) as *const (),
            n_tasks,
            active_bg,
        });
        g.generation = g.generation.wrapping_add(1);
    }
    sh.cv_work.notify_all();

    // Caller participates as worker 0 immediately
    loop {
        let idx = sh.next_task.fetch_add(1, Ordering::Relaxed);
        if idx >= n_tasks {
            break;
        }
        f(idx);
    }

    // Wait for all active background workers to finish
    if sh.remaining_bg.load(Ordering::Acquire) != 0 {
        let mut g = sh.state.lock().unwrap();
        while sh.remaining_bg.load(Ordering::Acquire) != 0 {
            g = sh.cv_done.wait(g).unwrap();
        }
    }
    {
        let mut g = sh.state.lock().unwrap();
        g.job = None;
    }
}

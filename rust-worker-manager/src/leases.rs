use std::collections::{HashMap, HashSet};
use std::time::{Duration, Instant};

/// Remembers when each worker was last needed. The ticket is the worker's name.
pub struct Leases {
    ttl: Duration,
    last_renewal: HashMap<String, Instant>,
    expired: HashSet<String>,
}

impl Leases {
    pub fn new(ttl: Duration) -> Self {
        Self {
            ttl,
            last_renewal: HashMap::new(),
            expired: HashSet::new(),
        }
    }

    /// Reset the worker's timer. Returns false if its lease has already run out.
    pub fn renew(&mut self, ticket: String) -> bool {
        if self.expired.contains(&ticket) {
            return false;
        }
        self.last_renewal.insert(ticket, Instant::now());
        true
    }

    /// Seconds left for every worker that is still leased.
    pub fn seconds_left(&self) -> HashMap<String, f64> {
        let left = |renewed: &Instant| self.ttl.saturating_sub(renewed.elapsed()).as_secs_f64();
        self.last_renewal
            .iter()
            .map(|(ticket, renewed)| (ticket.clone(), left(renewed)))
            .collect()
    }

    /// Return the workers whose lease has just run out.
    pub fn take_expired(&mut self) -> Vec<String> {
        let ttl = self.ttl;
        let expired: Vec<String> = self
            .last_renewal
            .extract_if(|_, renewed| renewed.elapsed() > ttl)
            .map(|(ticket, _)| ticket)
            .collect();
        self.expired.extend(expired.iter().cloned());
        expired
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_renewed_worker_is_kept() {
        let mut leases = Leases::new(Duration::from_secs(60));
        assert!(leases.renew("worker".into()));
        assert!(leases.take_expired().is_empty());
    }

    #[test]
    fn a_silent_worker_expires_for_good() {
        let mut leases = Leases::new(Duration::from_millis(1));
        leases.renew("worker".into());
        std::thread::sleep(Duration::from_millis(5));
        assert_eq!(leases.take_expired(), ["worker"]);
        assert!(!leases.renew("worker".into()));
    }
}

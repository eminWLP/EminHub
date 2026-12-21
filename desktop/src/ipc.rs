//! Studio IPC entry points. Routing, workers and approvals live in separate modules.
mod approval;
mod fixtures;
mod handlers;
mod ingress;
mod router;
mod workers;

pub(crate) use approval::approve_external;
pub(crate) use handlers::{IpcState, spawn_recovery};
pub(crate) use ingress::{
    parse_request, queue_raw, reject_raw, split_envelope, transport_ticket, trusted_ipc_source,
};
pub(crate) use router::{dispatch, route};
pub(crate) use workers::{
    ProgressMailbox, RateLimiter, WorkQueues, busy_reply, rate_limited_reply,
};

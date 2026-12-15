/* Included in the *server*, not the receiver. The transport return only
 * gates a lookup of independently held state. No packet data are forwarded. */
static BOOL joined_window_r15;
BOOL df_nc05_refresh_peer_r15(struct r15_peer *out)
{
    if (!joined_window_r15 || !out || channel.ready || channel.loan ||
        channel.quarantine || channel.owner != GetCurrentThreadId() ||
        !private_handle(channel.rx.pipe) || !current(channel.rx.pipe, channel.limit))
        return FALSE;
    out->endpoint = channel.rx.pipe;
    out->deadline = channel.limit;
    out->reg = channel.pin.original;
    return TRUE;
}
static void receive_then_join_r15(void)
{
    if (df_nc05_receive_match_r15() != TRUE) return;
    if (channel.ready || channel.loan || channel.quarantine) return;
    joined_window_r15 = TRUE;
    const BOOL retired = df_nc05_join_r15();
    joined_window_r15 = FALSE;
    /* Matched transport is not a successful protected handoff. Make the
     * server retain its loan on any uncertain or denied guard result. */
    if (retired != TRUE) channel.quarantine = TRUE;
}

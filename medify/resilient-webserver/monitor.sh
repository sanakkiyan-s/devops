#!/bin/bash
# =============================================================================
# Enhanced Health Monitor - Senior DevOps Version
# Monitors service health with advanced features:
# - Response time tracking
# - Configurable thresholds
# - JSON logging
# - Webhook alerting (Slack/PagerDuty)
# - Prometheus pushgateway integration
# =============================================================================

set -euo pipefail

# Configuration (can be overridden via environment variables)
URL="${MONITOR_URL:-http://devops-intern.local}"
HEALTH_ENDPOINT="${HEALTH_ENDPOINT:-/health}"
CHECK_INTERVAL="${CHECK_INTERVAL:-5}"
TIMEOUT="${TIMEOUT:-5}"
LOG_FILE="${LOG_FILE:-/var/log/resilient-webserver/monitor.log}"
LOG_FORMAT="${LOG_FORMAT:-json}"  # json or text

# Alert thresholds
RESPONSE_TIME_WARN="${RESPONSE_TIME_WARN:-500}"   # ms
RESPONSE_TIME_CRIT="${RESPONSE_TIME_CRIT:-1000}"  # ms
CONSECUTIVE_FAILURES_ALERT="${CONSECUTIVE_FAILURES_ALERT:-3}"

# Alerting endpoints (optional)
SLACK_WEBHOOK_URL="${SLACK_WEBHOOK_URL:-}"
PAGERDUTY_KEY="${PAGERDUTY_KEY:-}"
PUSHGATEWAY_URL="${PUSHGATEWAY_URL:-}"

# State tracking
consecutive_failures=0
last_status="UP"

# =============================================================================
# Logging Functions
# =============================================================================
log_json() {
    local level="$1"
    local message="$2"
    local status="${3:-}"
    local response_time="${4:-}"
    local status_code="${5:-}"
    
    cat <<EOF
{"timestamp":"$(date -u +%Y-%m-%dT%H:%M:%SZ)","level":"${level}","message":"${message}","service":"health-monitor","target":"${URL}","status":"${status}","response_time_ms":${response_time:-0},"status_code":"${status_code}"}
EOF
}

log_text() {
    local level="$1"
    local message="$2"
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] [${level}] ${message}"
}

log() {
    local level="$1"
    shift
    
    if [ "$LOG_FORMAT" = "json" ]; then
        log_json "$level" "$@"
    else
        log_text "$level" "$*"
    fi
}

# =============================================================================
# Alert Functions
# =============================================================================
send_slack_alert() {
    local status="$1"
    local message="$2"
    
    if [ -z "$SLACK_WEBHOOK_URL" ]; then
        return
    fi
    
    local color="good"
    [ "$status" = "DOWN" ] && color="danger"
    [ "$status" = "DEGRADED" ] && color="warning"
    
    curl -s -X POST "$SLACK_WEBHOOK_URL" \
        -H 'Content-Type: application/json' \
        -d "{
            \"attachments\": [{
                \"color\": \"${color}\",
                \"title\": \"Service Health Alert: ${status}\",
                \"text\": \"${message}\",
                \"fields\": [
                    {\"title\": \"Service\", \"value\": \"${URL}\", \"short\": true},
                    {\"title\": \"Time\", \"value\": \"$(date -u +%Y-%m-%dT%H:%M:%SZ)\", \"short\": true}
                ]
            }]
        }" > /dev/null 2>&1 || true
}

push_metrics() {
    if [ -z "$PUSHGATEWAY_URL" ]; then
        return
    fi
    
    local status_code="$1"
    local response_time="$2"
    local is_up=$( [ "$status_code" = "200" ] && echo 1 || echo 0 )
    
    cat <<EOF | curl -s --data-binary @- "${PUSHGATEWAY_URL}/metrics/job/health_monitor/instance/${URL}" > /dev/null 2>&1 || true
# HELP health_check_up Whether the service is up
# TYPE health_check_up gauge
health_check_up ${is_up}
# HELP health_check_response_time_ms Response time in milliseconds
# TYPE health_check_response_time_ms gauge
health_check_response_time_ms ${response_time}
# HELP health_check_status_code HTTP status code
# TYPE health_check_status_code gauge
health_check_status_code ${status_code}
EOF
}

# =============================================================================
# Health Check Function
# =============================================================================
check_health() {
    local full_url="${URL}${HEALTH_ENDPOINT}"
    local start_time=$(date +%s%3N)
    
    # Perform health check
    local http_response
    http_response=$(curl -s -o /dev/null -w "%{http_code}" \
        --connect-timeout "$TIMEOUT" \
        --max-time "$TIMEOUT" \
        "$full_url" 2>/dev/null) || http_response="000"
    
    local end_time=$(date +%s%3N)
    local response_time=$((end_time - start_time))
    
    # Determine status
    local status="UP"
    local log_level="INFO"
    
    if [ "$http_response" != "200" ]; then
        status="DOWN"
        log_level="ERROR"
        ((consecutive_failures++)) || true
        
        # Alert after consecutive failures
        if [ "$consecutive_failures" -eq "$CONSECUTIVE_FAILURES_ALERT" ]; then
            send_slack_alert "DOWN" "Service has been DOWN for ${consecutive_failures} consecutive checks. Status code: ${http_response}"
        fi
    else
        # Check response time thresholds
        if [ "$response_time" -gt "$RESPONSE_TIME_CRIT" ]; then
            status="DEGRADED"
            log_level="WARN"
        elif [ "$response_time" -gt "$RESPONSE_TIME_WARN" ]; then
            log_level="WARN"
        fi
        
        # Recovery alert
        if [ "$consecutive_failures" -ge "$CONSECUTIVE_FAILURES_ALERT" ]; then
            send_slack_alert "RECOVERED" "Service has recovered after ${consecutive_failures} failures"
        fi
        
        consecutive_failures=0
    fi
    
    # Log result
    log "$log_level" "Health check result" "$status" "$response_time" "$http_response" | tee -a "$LOG_FILE"
    
    # Push metrics to Prometheus
    push_metrics "$http_response" "$response_time"
    
    # Update last status
    last_status="$status"
}

# =============================================================================
# Main Loop
# =============================================================================
main() {
    echo "=== Resilient Webserver Health Monitor ===" | tee -a "$LOG_FILE"
    log "INFO" "Starting health monitor" "" "" "" | tee -a "$LOG_FILE"
    log "INFO" "Target: ${URL}${HEALTH_ENDPOINT}, Interval: ${CHECK_INTERVAL}s" "" "" "" | tee -a "$LOG_FILE"
    
    # Create log directory if needed
    mkdir -p "$(dirname "$LOG_FILE")" 2>/dev/null || true
    
    while true; do
        check_health
        sleep "$CHECK_INTERVAL"
    done
}

# Handle signals for graceful shutdown
trap 'log "INFO" "Received shutdown signal, exiting..." "" "" "" | tee -a "$LOG_FILE"; exit 0' SIGTERM SIGINT

# Run main
main "$@"
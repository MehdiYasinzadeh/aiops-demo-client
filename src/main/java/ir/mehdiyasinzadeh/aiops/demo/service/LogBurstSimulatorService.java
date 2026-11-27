package ir.mehdiyasinzadeh.aiops.demo.service;

import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Service;

import java.sql.SQLException;
import java.sql.SQLTransientConnectionException;

/**
 * Emits a realistic bounded burst of 10 normal INFO logs and 3 interleaved ERROR exceptions
 * (database SQL error, Hikari connection pool timeout, and programmer NullPointerException)
 * using standard SLF4J Logger calls.
 */
@Slf4j
@Service
public class LogBurstSimulatorService implements ApplicationRunner {

    private final boolean autoRun;

    public LogBurstSimulatorService(@Value("${demo.auto-run:false}") boolean autoRun) {
        this.autoRun = autoRun;
    }

    @Override
    public void run(ApplicationArguments args) {
        if (autoRun) {
            emitBurst();
        }
    }

    public int emitBurst() {
        // 2 normal logs
        log.info("Transmitter request received: GET /api/v1/orders/inquiry?referenceId=5071686");
        log.info("Hibernate: select hit1_0.id, hit1_0.code, hit1_0.name from core.http_identifier_type hit1_0 where hit1_0.code=?");

        // Error 1: Database SQL syntax / constraint error
        triggerSqlSyntaxError();

        // 3 normal logs
        log.info("Loaded downstream gateway configuration from ConfigServer (profile=prod)");
        log.info("Validating payload schema for batch transmission jobId=98271");
        log.info("Hibernate: select o1_0.id, o1_0.status, o1_0.updated_at from core.transmission_order o1_0 where o1_0.id=?");

        // Error 2: Database connection pool timeout (HikariCP)
        triggerDatabasePoolTimeout();

        // 3 normal logs
        log.info("Dispatched outbound HTTP transmission to partner gateway (status=200, duration=42ms)");
        log.info("Updated transmission audit state to COMPLETED for referenceId=5071686");
        log.info("Caffeine cache lookup hit for identifier_code=TX_STANDARD");

        // Error 3: Programmer error (NullPointerException)
        triggerProgrammerNullPointerError();

        // 2 normal logs
        log.info("Flushed transaction metrics snapshot for api-transmitter-demo");
        log.info("Request processing finished cleanly for correlationId=208861");

        return 13;
    }

    private void triggerSqlSyntaxError() {
        try {
            executeInvalidSqlQuery();
        } catch (SQLException ex) {
            log.error("SQL Error: 0, SQLState: 42601 - Failed to execute query in OrderRepository", ex);
        }
    }

    private void executeInvalidSqlQuery() throws SQLException {
        throw new SQLException("ERROR: syntax error at or near \"WHERE\" in statement [select * from core.orders where]", "42601");
    }

    private void triggerDatabasePoolTimeout() {
        try {
            acquireJdbcConnectionFromPool();
        } catch (SQLTransientConnectionException ex) {
            log.error("Failed to obtain JDBC Connection: HikariPool-1 - Connection is not available, request timed out after 30000ms.", ex);
        }
    }

    private void acquireJdbcConnectionFromPool() throws SQLTransientConnectionException {
        throw new SQLTransientConnectionException("HikariPool-1 - Connection is not available, request timed out after 30000ms.");
    }

    @SuppressWarnings("DataFlowIssue")
    private void triggerProgrammerNullPointerError() {
        try {
            String targetPayload = null;
            targetPayload.trim();
        } catch (NullPointerException ex) {
            log.error("Unhandled NullPointerException in TransmissionDispatcher.dispatchPayload", ex);
        }
    }
}

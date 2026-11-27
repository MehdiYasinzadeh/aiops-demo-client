package ir.mehdiyasinzadeh.aiops.demo.controller;

import ir.mehdiyasinzadeh.aiops.demo.service.LogBurstSimulatorService;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

@RestController
@RequestMapping("/api")
@RequiredArgsConstructor
public class SimulationController {

    private final LogBurstSimulatorService simulatorService;

    @PostMapping("/simulate-burst")
    public ResponseEntity<Map<String, Object>> simulateBurst() {
        int emittedCount = simulatorService.emitBurst();
        return ResponseEntity.ok(Map.of(
                "status", "completed",
                "emittedLogs", emittedCount,
                "normalCount", 10,
                "errorCount", 3
        ));
    }
}

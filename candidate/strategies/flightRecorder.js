/** Flight recorder: one plain-English line per decision, timestamped in simulated seconds. */
export function createFlightRecorder(tools) {
  const entries = [];
  return {
    entries,
    log(step, why) {
      const simTime = tools.getRobotState().data.simTime;
      entries.push({ simTime, step, why });
      console.log(`[atlas t=${simTime.toFixed(2)}s] ${step}: ${why}`);
    },
  };
}

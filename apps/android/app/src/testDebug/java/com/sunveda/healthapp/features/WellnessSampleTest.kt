package com.sunveda.healthapp.features

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class WellnessSampleTest {
    @Test
    fun missingAccessAndInterruptedReadRequireAnExplicitReadAfterGrant() {
        val steps = SampleMetric.STEPS
        val heart = SampleMetric.HEART_RATE
        val start = WellnessSample()
        assertNull(start.result)
        val missing = start.read(heart)
        assertEquals(SampleRead(heart, ReadOutcome.NEEDS_ACCESS), missing.result)
        assertEquals(setOf(steps), missing.grants)
        val allowed = missing.grant(heart)
        assertEquals(SampleRead(heart, ReadOutcome.GRANTED), allowed.result)
        val displayed = allowed.read(heart)
        assertEquals(SampleRead(heart, ReadOutcome.RECORDS), displayed.result)
        val interrupted = displayed.interrupt(heart)
        assertEquals(SampleRead(heart, ReadOutcome.INTERRUPTED), interrupted.result)
        assertEquals(SampleRead(heart, ReadOutcome.NEEDS_ACCESS), interrupted.read(heart).result)
        assertEquals(SampleRead(steps, ReadOutcome.RECORDS), interrupted.read(steps).result)
        assertEquals(listOf("11月2日：0歩", "11月3日：600歩"), steps.records(SamplePeriod.ALL))
        assertEquals(listOf("11月3日：72回/分"), heart.records(SamplePeriod.ALL))
    }

    @Test
    fun startingWithoutAccessAllowsEitherMetricToBeGrantedIndependently() {
        for (metric in SampleMetric.entries) {
            val other = SampleMetric.entries.single { it != metric }
            val start = WellnessSample(SampleScenario.NONE)
            assertNull(start.result)
            assertEquals(ReadOutcome.NEEDS_ACCESS, start.read(metric).result?.outcome)
            val allowed = start.grant(metric)
            assertEquals(setOf(metric), allowed.grants)
            assertEquals(ReadOutcome.GRANTED, allowed.result?.outcome)
            assertEquals(ReadOutcome.RECORDS, allowed.read(metric).result?.outcome)
            assertEquals(ReadOutcome.NEEDS_ACCESS, allowed.read(other).result?.outcome)
            assertEquals(emptySet<SampleMetric>(), WellnessSample(allowed.scenario).grants)
        }
    }

    @Test
    fun resettingTheScenarioDropsReadsAndRestoresItsOriginalGrants() {
        val steps = SampleMetric.STEPS
        val heart = SampleMetric.HEART_RATE
        val revoked = WellnessSample(SampleScenario.BOTH).interrupt(steps)
        assertEquals(setOf(heart), revoked.grants)
        val restored = revoked.grant(steps)
        assertEquals(SampleRead(steps, ReadOutcome.GRANTED), restored.result)
        val reset = WellnessSample(restored.scenario)
        assertNull(reset.result)
        assertEquals(setOf(steps, heart), reset.grants)
        assertEquals(setOf(steps), WellnessSample(SampleScenario.STEPS_ONLY).grants)
    }
}

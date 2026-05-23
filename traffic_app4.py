import streamlit as st
import simpy
import random
import statistics
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

# Configure Streamlit page
st.set_page_config(
    page_title="KANTO MAA Traffic Intersection",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Poppins:wght@300;500;700&display=swap');
        
        * {
            font-family: 'Poppins', sans-serif;
        }
        
        h1 {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
            font-weight: 700;
            font-size: 2.5em;
        }
        
        h2 {
            color: #2d3748;
            border-bottom: 3px solid #667eea;
            padding-bottom: 10px;
            font-weight: 700;
        }
        
        .status-peak {
            background-color: #fed7d7;
            color: #c53030;
            padding: 10px 15px;
            border-radius: 5px;
            font-weight: 600;
        }
        
        .status-offpeak {
            background-color: #c6f6d5;
            color: #22543d;
            padding: 10px 15px;
            border-radius: 5px;
            font-weight: 600;
        }
        
        .insight-box {
            background: white;
            border: 2px solid #667eea;
            padding: 20px;
            border-radius: 8px;
            margin: 15px 0;
            color: #2d3748;
            font-weight: 500;
            box-shadow: 0 4px 12px rgba(102, 126, 234, 0.15);
        }
    </style>
""", unsafe_allow_html=True)

# ============================================================================
# REALISTIC TRAFFIC SIMULATION
# ============================================================================

class RoadSimulation:
    """Single road traffic light simulation"""
    
    GREEN_TIME = 180  
    RED_TIME = 120   
    SERVICE_TIME = 1  
    
    def __init__(self, env, road_name, arrival_rate, sim_time_seconds, multiplier=1.0, is_peak=True):
        self.env = env
        self.road_name = road_name
        self.arrival_interval = 3600 / (arrival_rate * multiplier)
        self.sim_time = sim_time_seconds
        self.intersection = simpy.Resource(env, capacity=1)
        self.is_peak = is_peak
        
        self.wait_times = []
        self.queue_lengths = []
        self.number_in = 0
        self.number_out = 0
        self.busy_time = 0
        self.light_green = True
        
    def traffic_light(self):
        """Simulate traffic signal cycling"""
        while self.env.now < self.sim_time:
            self.light_green = True
            yield self.env.timeout(self.GREEN_TIME)
            self.light_green = False
            yield self.env.timeout(self.RED_TIME)
    
    def vehicle(self, vehicle_id):
        """Process a single vehicle through intersection"""
        arrival_time = self.env.now
        
        with self.intersection.request() as request:
            yield request
            
            # Vehicle waits for green light
            while not self.light_green and self.env.now < self.sim_time:
                yield self.env.timeout(1)
            
            if self.env.now >= self.sim_time:
                return
            
            wait_time = self.env.now - arrival_time
            self.wait_times.append(wait_time)
            
            # Service time - realistic crossing time
            if self.is_peak:
                service_time = np.random.uniform(2.5, 3.5)
            else:
                service_time = np.random.uniform(0.8, 1.2)
            
            yield self.env.timeout(service_time)
            self.busy_time += service_time
        
        self.number_out += 1
    
    def vehicle_generator(self):
        """Generate vehicles with realistic intervals"""
        vehicle_id = 0
        while self.env.now < self.sim_time:
            yield self.env.timeout(random.expovariate(1.0 / self.arrival_interval))
            if self.env.now < self.sim_time:
                self.number_in += 1
                vehicle_id += 1
                self.env.process(self.vehicle(vehicle_id))
    
    def queue_monitor(self):
        """Monitor queue length over time"""
        while self.env.now < self.sim_time:
            self.queue_lengths.append(len(self.intersection.queue))
            yield self.env.timeout(1)
    
    def get_metrics(self):
        """Return calculated metrics"""
        if not self.wait_times:
            avg_wait = 0
            p90_wait = 0
            p95_wait = 0
        else:
            avg_wait = statistics.mean(self.wait_times)
            p90_wait = np.percentile(self.wait_times, 90)
            p95_wait = np.percentile(self.wait_times, 95)
        
        avg_queue = statistics.mean(self.queue_lengths) if self.queue_lengths else 0
        max_queue = max(self.queue_lengths) if self.queue_lengths else 0
        signal_util = (self.busy_time / self.sim_time) * 100 if self.sim_time > 0 else 0
        
        return {
            'road_name': self.road_name,
            'vehicles_entered': self.number_in,
            'vehicles_passed': self.number_out,
            'avg_wait_time': avg_wait,
            'p90_wait': p90_wait,
            'p95_wait': p95_wait,
            'avg_queue_length': avg_queue,
            'max_queue_length': max_queue,
            'signal_utilization': signal_util,
            'wait_times': self.wait_times,
            'queue_lengths': self.queue_lengths,
            'total_wait_time': sum(self.wait_times)
        }

def run_simulation(arrival_rate, sim_hours, road_multipliers, is_peak=True):
    """Run simulation for all three roads with given multipliers"""
    sim_time_seconds = sim_hours * 3600
    
    all_metrics = []
    
    for road_name, multiplier in road_multipliers.items():
        env = simpy.Environment()
        road_sim = RoadSimulation(env, road_name, arrival_rate, sim_time_seconds, multiplier, is_peak=is_peak)
        
        env.process(road_sim.traffic_light())
        env.process(road_sim.vehicle_generator())
        env.process(road_sim.queue_monitor())
        
        env.run(until=sim_time_seconds)
        
        all_metrics.append(road_sim.get_metrics())
    
    return all_metrics

# ============================================================================
# STREAMLIT INTERFACE
# ============================================================================

st.markdown("# 🚗 KANTO MAA Traffic Intersection Simulation")
st.markdown("*Realistic traffic modeling with replications*")
st.markdown("---")

# Sidebar configuration
st.sidebar.markdown("# ⚙️ Simulation Settings")
st.sidebar.markdown("---")

col1, col2, col3 = st.sidebar.columns(3)

with col1:
    st.markdown("### Peak Hours")
    peak_duration = st.slider(
        "Peak Duration (hours)",
        min_value=1,
        max_value=8,
        value=4,
        step=1,
        key="peak_duration"
    )
    peak_vehicles = st.slider(
        "Peak Vehicles/Hour",
        min_value=1500,
        max_value=2000,
        value=1750,
        step=50,
        key="peak_vehicles"
    )

with col2:
    st.markdown("### Off-Peak Hours")
    offpeak_duration = st.slider(
        "Off-Peak Duration (hours)",
        min_value=1,
        max_value=12,
        value=6,
        step=1,
        key="offpeak_duration"
    )
    offpeak_vehicles = st.slider(
        "Off-Peak Vehicles/Hour",
        min_value=800,
        max_value=1000,
        value=900,
        step=50,
        key="offpeak_vehicles"
    )

with col3:
    st.markdown("### Replications")
    num_replications = st.slider(
        "Number of Replications",
        min_value=1,
        max_value=19,
        value=3,
        step=1,
        key="num_replications"
    )
    st.markdown(f"<div class='status-peak'>**Replications: {num_replications}**</div>", unsafe_allow_html=True)

st.sidebar.markdown("---")

# Run simulations
if st.sidebar.button("🚦 Run Simulations", use_container_width=True, type="primary"):
    
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    # Cumulative results across all replications
    total_peak_vehicles_entered = 0
    total_peak_vehicles_passed = 0
    all_peak_wait_times = []
    all_peak_queue_lengths = []
    total_peak_busy_time = 0
    
    total_offpeak_vehicles_entered = 0
    total_offpeak_vehicles_passed = 0
    all_offpeak_wait_times = []
    all_offpeak_queue_lengths = []
    total_offpeak_busy_time = 0
    
    # Run multiple replications
    for rep in range(num_replications):
        status_text.info(f"⏳ Running Replication {rep+1}/{num_replications}...")
        progress = ((rep + 1) / num_replications) * 100
        progress_bar.progress(int(progress))
        
        # Generate random multipliers for this replication
        peak_random_base = np.array([np.random.uniform(0.3, 0.4), 
                                     np.random.uniform(0.3, 0.4), 
                                     np.random.uniform(0.2, 0.3)])
        peak_multipliers_norm = peak_random_base / peak_random_base.sum()
        peak_road_multipliers = {
            'MAA': peak_multipliers_norm[0],
            'MATINA': peak_multipliers_norm[1],
            'SANDAWA': peak_multipliers_norm[2]
        }
        
        offpeak_random_base = np.array([np.random.uniform(0.3, 0.4),
                                        np.random.uniform(0.3, 0.4),
                                        np.random.uniform(0.2, 0.3)])
        offpeak_multipliers_norm = offpeak_random_base / offpeak_random_base.sum()
        offpeak_road_multipliers = {
            'MAA': offpeak_multipliers_norm[0],
            'MATINA': offpeak_multipliers_norm[1],
            'SANDAWA': offpeak_multipliers_norm[2]
        }
        
        # Run peak and off-peak for this replication
        peak_metrics = run_simulation(peak_vehicles, peak_duration, peak_road_multipliers, is_peak=True)
        offpeak_metrics = run_simulation(offpeak_vehicles, offpeak_duration, offpeak_road_multipliers, is_peak=False)
        
        # Accumulate PEAK results
        for metric in peak_metrics:
            total_peak_vehicles_entered += metric['vehicles_entered']
            total_peak_vehicles_passed += metric['vehicles_passed']
            all_peak_wait_times.extend(metric['wait_times'])
            all_peak_queue_lengths.extend(metric['queue_lengths'])
            total_peak_busy_time += metric['signal_utilization'] * peak_duration * 3600 / 100
        
        # Accumulate OFF-PEAK results
        for metric in offpeak_metrics:
            total_offpeak_vehicles_entered += metric['vehicles_entered']
            total_offpeak_vehicles_passed += metric['vehicles_passed']
            all_offpeak_wait_times.extend(metric['wait_times'])
            all_offpeak_queue_lengths.extend(metric['queue_lengths'])
            total_offpeak_busy_time += metric['signal_utilization'] * offpeak_duration * 3600 / 100
    
    progress_bar.progress(100)
    status_text.success(f"✅ {num_replications} Replications Complete!")
    
    # Calculate aggregated metrics from accumulated data
    peak_sim_time = peak_duration * 3600 * num_replications
    offpeak_sim_time = offpeak_duration * 3600 * num_replications
    
    peak_avg = {
        'vehicles_entered': total_peak_vehicles_entered,
        'vehicles_passed': total_peak_vehicles_passed,
        'avg_wait_time': np.mean(all_peak_wait_times) if all_peak_wait_times else 0,
        'p90_wait': np.percentile(all_peak_wait_times, 90) if all_peak_wait_times else 0,
        'p95_wait': np.percentile(all_peak_wait_times, 95) if all_peak_wait_times else 0,
        'avg_queue_length': np.mean(all_peak_queue_lengths) if all_peak_queue_lengths else 0,
        'max_queue_length': max(all_peak_queue_lengths) if all_peak_queue_lengths else 0,
        'signal_utilization': (total_peak_busy_time / peak_sim_time * 100) if peak_sim_time > 0 else 0,
    }
    
    offpeak_avg = {
        'vehicles_entered': total_offpeak_vehicles_entered,
        'vehicles_passed': total_offpeak_vehicles_passed,
        'avg_wait_time': np.mean(all_offpeak_wait_times) if all_offpeak_wait_times else 0,
        'p90_wait': np.percentile(all_offpeak_wait_times, 90) if all_offpeak_wait_times else 0,
        'p95_wait': np.percentile(all_offpeak_wait_times, 95) if all_offpeak_wait_times else 0,
        'avg_queue_length': np.mean(all_offpeak_queue_lengths) if all_offpeak_queue_lengths else 0,
        'max_queue_length': max(all_offpeak_queue_lengths) if all_offpeak_queue_lengths else 0,
        'signal_utilization': (total_offpeak_busy_time / offpeak_sim_time * 100) if offpeak_sim_time > 0 else 0,
    }
    
    st.markdown("---")
    
    # ========================================================================
    # REPLICATION SUMMARY
    # ========================================================================
    st.markdown(f"## 📊 Replication Summary ({num_replications} Runs - ACCUMULATED RESULTS)")
    
    rep_info = st.columns(3)
    
    with rep_info[0]:
        st.metric("Total Replications", f"{num_replications}")
    
    with rep_info[1]:
        st.metric("Simulation Type", "Accumulated")
    
    with rep_info[2]:
        st.metric("Total Simulation Time", f"Peak: {peak_duration * num_replications}h | Off-Peak: {offpeak_duration * num_replications}h")
    
    st.markdown("---")
    
    # ========================================================================
    # PEAK HOURS KEY METRICS
    # ========================================================================
    st.markdown("## 📊 Peak Hours - Accumulated Results")
    st.error(f"⚠️ PEAK HOURS: {peak_vehicles} veh/h | {num_replications} × {peak_duration}h = {peak_duration * num_replications}h total")
    
    peak_metric_cols = st.columns(6)
    
    with peak_metric_cols[0]:
        st.markdown(f"<div class='status-peak'><b>PEAK TOTAL</b><br>{num_replications}×{peak_duration}h @ {peak_vehicles} veh/h</div>", unsafe_allow_html=True)
    
    with peak_metric_cols[1]:
        st.metric("Total Vehicles", f"{peak_avg['vehicles_entered']:,}")
    
    with peak_metric_cols[2]:
        st.metric("Avg Wait (s)", f"{peak_avg['avg_wait_time']:.1f}s")
    
    with peak_metric_cols[3]:
        st.metric("90th %ile (s)", f"{peak_avg['p90_wait']:.1f}s")
    
    with peak_metric_cols[4]:
        st.metric("Avg Queue", f"{peak_avg['avg_queue_length']:.2f}")
    
    with peak_metric_cols[5]:
        st.metric("Signal %", f"{peak_avg['signal_utilization']:.1f}%")
    
    st.markdown("---")
    
    # ========================================================================
    # OFF-PEAK HOURS KEY METRICS
    # ========================================================================
    st.markdown("## 📊 Off-Peak Hours - Accumulated Results")
    st.success(f"✅ OFF-PEAK HOURS: {offpeak_vehicles} veh/h | {num_replications} × {offpeak_duration}h = {offpeak_duration * num_replications}h total")
    
    offpeak_metric_cols = st.columns(6)
    
    with offpeak_metric_cols[0]:
        st.markdown(f"<div class='status-offpeak'><b>OFF-PEAK TOTAL</b><br>{num_replications}×{offpeak_duration}h @ {offpeak_vehicles} veh/h</div>", unsafe_allow_html=True)
    
    with offpeak_metric_cols[1]:
        st.metric("Total Vehicles", f"{offpeak_avg['vehicles_entered']:,}")
    
    with offpeak_metric_cols[2]:
        st.metric("Avg Wait (s)", f"{offpeak_avg['avg_wait_time']:.1f}s")
    
    with offpeak_metric_cols[3]:
        st.metric("90th %ile (s)", f"{offpeak_avg['p90_wait']:.1f}s")
    
    with offpeak_metric_cols[4]:
        st.metric("Avg Queue", f"{offpeak_avg['avg_queue_length']:.2f}")
    
    with offpeak_metric_cols[5]:
        st.metric("Signal %", f"{offpeak_avg['signal_utilization']:.1f}%")
    
    st.markdown("---")
    
    # ========================================================================
    # COMPARISON GAPS
    # ========================================================================
    st.markdown("## 📊 Peak vs Off-Peak Gap Analysis")
    
    wait_gap = peak_avg['avg_wait_time'] / offpeak_avg['avg_wait_time'] if offpeak_avg['avg_wait_time'] > 0 else 1
    queue_gap = peak_avg['avg_queue_length'] / offpeak_avg['avg_queue_length'] if offpeak_avg['avg_queue_length'] > 0 else 1
    signal_gap = peak_avg['signal_utilization'] / offpeak_avg['signal_utilization'] if offpeak_avg['signal_utilization'] > 0 else 1
    vehicles_gap = peak_avg['vehicles_entered'] / offpeak_avg['vehicles_entered'] if offpeak_avg['vehicles_entered'] > 0 else 1
    
    gap_cols = st.columns(4)
    
    with gap_cols[0]:
        st.metric(
            "Total Vehicles Gap",
            f"{vehicles_gap:.1f}x",
            f"Peak: {peak_avg['vehicles_entered']:,} | Off-Peak: {offpeak_avg['vehicles_entered']:,}"
        )
    
    with gap_cols[1]:
        st.metric(
            "Wait Time Gap",
            f"{wait_gap:.1f}x",
            f"Peak: {peak_avg['avg_wait_time']:.1f}s | Off-Peak: {offpeak_avg['avg_wait_time']:.1f}s"
        )
    
    with gap_cols[2]:
        st.metric(
            "Queue Length Gap",
            f"{queue_gap:.1f}x",
            f"Peak: {peak_avg['avg_queue_length']:.2f} | Off-Peak: {offpeak_avg['avg_queue_length']:.2f}"
        )
    
    with gap_cols[3]:
        st.metric(
            "Signal Util Gap",
            f"{signal_gap:.1f}x",
            f"Peak: {peak_avg['signal_utilization']:.1f}% | Off-Peak: {offpeak_avg['signal_utilization']:.1f}%"
        )
    
    st.markdown("---")
    
    # ========================================================================
    # COMPARATIVE CHARTS
    # ========================================================================
    st.markdown("## 📈 Comparative Analysis")
    
    chart_cols = st.columns(2)
    
    with chart_cols[0]:
        fig1 = go.Figure(data=[
            go.Bar(x=['Peak', 'Off-Peak'], 
                   y=[peak_avg['avg_wait_time'], offpeak_avg['avg_wait_time']], 
                   marker_color=['#f56565', '#48bb78'],
                   text=[f"{peak_avg['avg_wait_time']:.1f}s", f"{offpeak_avg['avg_wait_time']:.1f}s"],
                   textposition='outside')
        ])
        fig1.update_layout(
            title=f"Average Wait Time - {num_replications} Replications",
            yaxis_title="Time (seconds)",
            height=400,
            showlegend=False,
            template='plotly_white'
        )
        st.plotly_chart(fig1, use_container_width=True)
    
    with chart_cols[1]:
        fig2 = go.Figure(data=[
            go.Bar(x=['Peak', 'Off-Peak'], 
                   y=[peak_avg['avg_queue_length'], offpeak_avg['avg_queue_length']], 
                   marker_color=['#f56565', '#48bb78'],
                   text=[f"{peak_avg['avg_queue_length']:.2f}", f"{offpeak_avg['avg_queue_length']:.2f}"],
                   textposition='outside')
        ])
        fig2.update_layout(
            title=f"Average Queue Length - {num_replications} Replications",
            yaxis_title="Vehicles",
            height=400,
            showlegend=False,
            template='plotly_white'
        )
        st.plotly_chart(fig2, use_container_width=True)
    
    fig3 = go.Figure(data=[
        go.Bar(x=['Peak', 'Off-Peak'], 
               y=[peak_avg['signal_utilization'], offpeak_avg['signal_utilization']], 
               marker_color=['#f56565', '#48bb78'],
               text=[f"{peak_avg['signal_utilization']:.1f}%", f"{offpeak_avg['signal_utilization']:.1f}%"],
               textposition='outside')
    ])
    fig3.update_layout(
        title=f"Signal Utilization - {num_replications} Replications",
        yaxis_title="Utilization (%)",
        height=400,
        yaxis=dict(range=[0, max(peak_avg['signal_utilization']*1.2, 100)]),
        showlegend=False,
        template='plotly_white'
    )
    st.plotly_chart(fig3, use_container_width=True)
    
    st.markdown("---")
    
    # ========================================================================
    # KEY INSIGHTS
    # ========================================================================
    st.markdown("## 💡 Key Insights")
    
    st.markdown(f"""
    <div class='insight-box'>
    <b>📊 Peak vs Off-Peak Comparison ({num_replications} Replications):</b><br><br>
    
    <b>Total Vehicles:</b> Peak has {vehicles_gap:.1f}x more total vehicles<br>
    • Peak: {peak_avg['vehicles_entered']:,} vehicles<br>
    • Off-Peak: {offpeak_avg['vehicles_entered']:,} vehicles<br><br>
    
    <b>Waiting Time:</b> Peak is {wait_gap:.1f}x worse<br>
    • Peak: {peak_avg['avg_wait_time']:.1f}s average wait<br>
    • Off-Peak: {offpeak_avg['avg_wait_time']:.1f}s average wait<br><br>
    
    <b>Queue Length:</b> Queues are {queue_gap:.1f}x longer in peak<br>
    • Peak: {peak_avg['avg_queue_length']:.2f} vehicles average<br>
    • Off-Peak: {offpeak_avg['avg_queue_length']:.2f} vehicles average<br><br>
    
    <b>Signal Stress:</b> Signals work {signal_gap:.1f}x harder in peak<br>
    • Peak: {peak_avg['signal_utilization']:.1f}% utilization<br>
    • Off-Peak: {offpeak_avg['signal_utilization']:.1f}% utilization
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("---")
    
    # ========================================================================
    # DETAILED RESULTS TABLE
    # ========================================================================
    st.markdown("## 📋 Detailed Results Table")
    
    results_df = pd.DataFrame({
        'Metric': [
            'Replications',
            'Total Time (hours)',
            'Vehicles/Hour',
            'Total Vehicles',
            'Vehicles Passed',
            'Avg Wait Time (s)',
            '90th %ile Wait (s)',
            'Avg Queue Length',
            'Max Queue Length',
            'Signal Utilization (%)'
        ],
        'Peak Hours': [
            f"{num_replications}",
            f"{peak_duration * num_replications}",
            f"{peak_vehicles}",
            f"{peak_avg['vehicles_entered']:,}",
            f"{peak_avg['vehicles_passed']:,}",
            f"{peak_avg['avg_wait_time']:.1f}",
            f"{peak_avg['p90_wait']:.1f}",
            f"{peak_avg['avg_queue_length']:.2f}",
            f"{peak_avg['max_queue_length']:.0f}",
            f"{peak_avg['signal_utilization']:.1f}"
        ],
        'Off-Peak Hours': [
            f"{num_replications}",
            f"{offpeak_duration * num_replications}",
            f"{offpeak_vehicles}",
            f"{offpeak_avg['vehicles_entered']:,}",
            f"{offpeak_avg['vehicles_passed']:,}",
            f"{offpeak_avg['avg_wait_time']:.1f}",
            f"{offpeak_avg['p90_wait']:.1f}",
            f"{offpeak_avg['avg_queue_length']:.2f}",
            f"{offpeak_avg['max_queue_length']:.0f}",
            f"{offpeak_avg['signal_utilization']:.1f}"
        ]
    })
    
    st.dataframe(results_df, use_container_width=True, hide_index=True)
    
    st.markdown("---")
    
    st.success(f"✅ Analysis Complete!")

else:
    st.info("👈 Configure parameters and click 'Run Simulations'")
    
    st.markdown("""
    ## About This Simulation
    
    This simulation models the KANTO MAA intersection with:
    
    - **Peak Hours**: 1500-2000 vehicles/hour 
    - **Off-Peak Hours**: 800-1000 vehicles/hour
    - **3 Roads**: MAA, MATINA, SANDAWA
    - **Realistic Traffic Signals**: 180s green, 120s red cycles
    - **Multiple Replications (1-19)**: Results accumulated
    
    ### Key Features
    ✨ **Accumulated Results**: All replications summed
    ✨ **Realistic Metrics**: Normal traffic patterns
    ✨ **Random Distribution**: Different per-road distribution each run
    ✨ **Comprehensive Analysis**: Wait times, queues, signal utilization
    """)
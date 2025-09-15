import plotly.express as px
import plotly.graph_objects as go
import logging
import pandas as pd
import plotly.subplots as sp
import numpy as np

def report_generate_avg_ar_returns_chart(df):
    # Remove duplicate funds
    df = df.drop_duplicates(subset=['Scheme Details'])
    
    # Chart for Scheme Details vs Avg_AR_Returns
    fig = px.bar(df, x='Scheme Details', y='Avg_AR_Returns', title='Average Annual Returns by Scheme')
    
    # Update layout for light theme and increase font sizes
    fig.update_layout(
        plot_bgcolor='#ffffff',
        paper_bgcolor='#ffffff',
        font_color='#333333',
        xaxis_title='Scheme Details',
        yaxis_title='Average Annual Returns (%)',
        xaxis=dict(showgrid=False, title_font=dict(size=18), tickfont=dict(size=14)),
        yaxis=dict(showgrid=False, title_font=dict(size=18), tickfont=dict(size=14)),
        title_font=dict(size=20),
    )
    
    # Show data labels with increased font size
    fig.update_traces(
        texttemplate='%{y:.2f}',
        textposition='outside',
        marker=dict(color='#1e88e5'),  # Changed to a blue that works well on white
        textfont=dict(size=18, color='#333333')  # Dark text for better visibility
    )
    
    return fig

def report_generate_avg_sip_returns_chart(df):
    # Remove duplicate funds
    df = df.drop_duplicates(subset=['Scheme Details'])
    
    # Chart for Scheme Details vs Avg_SIP_Returns
    fig = px.bar(df, x='Scheme Details', y='Avg_SIP_Returns', title='Average SIP Returns by Scheme')
    
    # Update layout for light theme and increase font sizes
    fig.update_layout(
        plot_bgcolor='#ffffff',
        paper_bgcolor='#ffffff',
        font_color='#333333',
        xaxis_title='Scheme Details',
        yaxis_title='Average SIP Returns (%)',
        xaxis=dict(showgrid=False, title_font=dict(size=18), tickfont=dict(size=14)),
        yaxis=dict(showgrid=False, title_font=dict(size=18), tickfont=dict(size=14)),
        title_font=dict(size=20),
    )
    
    # Show data labels with increased font size
    fig.update_traces(
        texttemplate='%{y:.2f}',
        textposition='outside',
        marker=dict(color='#f57c00'),  # Changed to a more muted orange for light background
        textfont=dict(size=18, color='#333333')  # Dark text for better visibility
    )
    
    return fig

def report_generate_52_week_nav_chart(df):
    # Create an explicit copy of the DataFrame
    df_clean = df.copy()
    
    # Remove duplicates
    df_clean = df_clean.drop_duplicates(subset=['Scheme Details'])
    
    # Handle NaN values before calculation
    df_clean = df_clean.dropna(subset=['52_Week_High_NAV', '52_Week_Low_NAV'])
    
    # Calculate percentage change using .loc
    df_clean.loc[:, 'pct_change'] = (
        (df_clean['52_Week_High_NAV'] - df_clean['52_Week_Low_NAV']) / 
        df_clean['52_Week_Low_NAV'] * 100
    ).round(2)
    
    # Remove any rows where pct_change is NaN or infinite
    df_clean = df_clean[df_clean['pct_change'].notna() & (df_clean['pct_change'].abs() != float('inf'))]
    
    # Sort by percentage change
    df_clean = df_clean.sort_values('pct_change', ascending=True)
    
    # Create figure with secondary y-axis
    fig = go.Figure()
    
    # Add bars for percentage change
    fig.add_trace(go.Bar(
        name='% Change Range',
        y=df_clean['Scheme Details'],
        x=df_clean['pct_change'],
        orientation='h',
        marker=dict(
            color='#2196f3',  # Updated blue color for light background
            line=dict(
                color='rgba(33, 150, 243, 1)',  # Matching border color
                width=1.5
            )
        ),
        hovertemplate='<b>%{y}</b><br>Change: %{x:.1f}%<extra></extra>'
    ))

    # Add text annotations for both low and high values
    for idx, row in df_clean.iterrows():
        # Low value annotation
        if pd.notna(row["52_Week_Low_NAV"]):  # Only add annotation if value is not NaN
            fig.add_annotation(
                x=0,
                y=row['Scheme Details'],
                text=f'₹{row["52_Week_Low_NAV"]:.2f}',
                showarrow=False,
                xanchor='right',
                xshift=-15,
                font=dict(
                    color='#e53935',  # Changed to a darker red for better visibility
                    size=14,
                    family='Arial'
                )
            )
        
        # High value annotation
        if pd.notna(row["52_Week_High_NAV"]):  # Only add annotation if value is not NaN
            fig.add_annotation(
                x=row['pct_change'],
                y=row['Scheme Details'],
                text=f'₹{row["52_Week_High_NAV"]:.2f}',
                showarrow=False,
                xanchor='left',
                xshift=15,
                font=dict(
                    color='#43a047',  # Changed to a darker green for better visibility
                    size=14,
                    family='Arial'
                )
            )
        
        # Percentage annotation in the middle of the bar
        if pd.notna(row["pct_change"]):  # Only add annotation if value is not NaN
            fig.add_annotation(
                x=row['pct_change']/2,
                y=row['Scheme Details'],
                text=f'{row["pct_change"]:.1f}%',
                showarrow=False,
                font=dict(
                    color='#ffffff',  # Changed to dark text for better visibility on blue bar
                    size=14,
                    family='Arial',
                    weight='bold'
                )
            )

    # Calculate the figure height based on number of funds
    num_funds = len(df_clean)
    row_height = 45
    margin_height = 150
    total_height = num_funds * row_height + margin_height
    
    # Update layout
    fig.update_layout(
        title=dict(
            text='52-Week NAV Range Analysis',
            font=dict(
                size=28,
                family='Arial',
                color='#333333'  # Changed to dark text on light background
            ),
            x=0.5,
            y=0.95
        ),
        plot_bgcolor='#ffffff',
        paper_bgcolor='#ffffff',
        font_color='#333333',
        showlegend=False,
        xaxis=dict(
            title=dict(
                text='Percentage Change (%)',
                font=dict(size=16, family='Arial'),
                standoff=20
            ),
            showgrid=False,
            zeroline=False,
            tickfont=dict(size=14, family='Arial')
        ),
        yaxis=dict(
            title=dict(
                text='Fund Name',
                font=dict(size=16, family='Arial'),
                standoff=20
            ),
            showgrid=False,
            zeroline=False,
            tickfont=dict(size=14, family='Arial')
        ),
        margin=dict(l=350, r=150, t=100, b=50),
        hoverlabel=dict(
            bgcolor='#f5f5f5',  # Light gray hover label background
            font_size=14,
            font_family='Arial'
        ),
        autosize=False,
        height=total_height
    )
    return fig

def generate_donut_chart(df):
    try:
        
        total_invested = df["Invested Value\n(INR)"].sum()
        total_gain_loss = df["Gain/Loss"].astype(float).sum()
        
        fig = go.Figure(data=go.Pie(
            labels=["Invested Value", "Gain/Loss"],
            values=[total_invested, total_gain_loss],
            hole=0.7,
            marker=dict(colors=["#2d50ec", "#00FF00"]),  # More subtle blue and green
            textinfo='label+percent',
            textposition='outside',
            pull=[0, 0.1],  # Slightly pull out the Gain/Loss slice
        ))
        


        fig.update_layout(
            paper_bgcolor="rgba(0, 0, 0, 0)",
            plot_bgcolor="rgba(0, 0, 0, 0)",
            font_color="#FFFFFF",
            title_font_color="#FFFFFF",
            showlegend=False,
            height=350,
            width=350,
            margin=dict(l=10, r=10, t=0, b=0),
        )

        return fig

    except Exception as e:
        logging.error(f"Error generating donut chart: {e}")
        raise

def generate_avg_ar_returns_chart(df):
    # Remove duplicate funds
    df = df.drop_duplicates(subset=['Scheme Details'])
    
    # Chart for Scheme Details vs Avg_AR_Returns
    fig = px.bar(df, x='Scheme Details', y='Avg_AR_Returns', title='Average Annual Returns by Scheme')
    
    # Update layout for dark theme and increase font sizes
    fig.update_layout(
        plot_bgcolor='#171918',
        paper_bgcolor='#171918',
        font_color='white',
        xaxis_title='Scheme Details',
        yaxis_title='Average Annual Returns (%)',
        xaxis=dict(showgrid=False, title_font=dict(size=24), tickfont=dict(size=24)),  # Increase axis title and tick font size
        yaxis=dict(showgrid=False, title_font=dict(size=24), tickfont=dict(size=24)),  # Increase axis title and tick font size
        title_font=dict(size=24),  # Increase title font size
    )
    
    # Show data labels with increased font size
    fig.update_traces(
        texttemplate='%{y:.2f}',
        textposition='outside',
        marker=dict(color='#063d74'),
        textfont=dict(size=24)  # Increase data label font size
    )
    
    return fig

def generate_avg_sip_returns_chart(df):
    # Remove duplicate funds
    df = df.drop_duplicates(subset=['Scheme Details'])
    
    # Chart for Scheme Details vs Avg_SIP_Returns
    fig = px.bar(df, x='Scheme Details', y='Avg_SIP_Returns', title='Average SIP Returns by Scheme')
    
    # Update layout for dark theme and increase font sizes
    fig.update_layout(
        plot_bgcolor='#171918',
        paper_bgcolor='#171918',
        font_color='white',
        xaxis_title='Scheme Details',
        yaxis_title='Average SIP Returns (%)',
        xaxis=dict(showgrid=False, title_font=dict(size=24), tickfont=dict(size=24)),  # Increase axis title and tick font size
        yaxis=dict(showgrid=False, title_font=dict(size=24), tickfont=dict(size=24)),  # Increase axis title and tick font size
        title_font=dict(size=24),  # Increase title font size
    )
    
    # Show data labels with increased font size
    fig.update_traces(
        texttemplate='%{y:.2f}',
        textposition='outside',
        marker=dict(color='#1e81b0'),
        textfont=dict(size=24)  # Increase data label font size
    )
    
    return fig

def generate_52_week_nav_chart(df):
    # Create an explicit copy of the DataFrame
    df_clean = df.copy()
    
    # Remove duplicates
    df_clean = df_clean.drop_duplicates(subset=['Scheme Details'])
    
    # Calculate percentage change using .loc
    df_clean.loc[:, 'pct_change'] = (
        (df_clean['52_Week_High_NAV'] - df_clean['52_Week_Low_NAV']) / 
        df_clean['52_Week_Low_NAV'] * 100
    ).round(2)
    
    # Sort by percentage change
    df_clean = df_clean.sort_values('pct_change', ascending=True)
    
    # Create figure with secondary y-axis
    fig = go.Figure()
    
    # Add bars for percentage change
    fig.add_trace(go.Bar(
        name='% Change Range',
        y=df_clean['Scheme Details'],
        x=df_clean['pct_change'],
        orientation='h',
        marker=dict(
            color='rgba(71, 169, 248, 0.6)',
            line=dict(color='rgba(71, 169, 248, 0.9)', width=1.5)
        ),
        hovertemplate='<b>%{y}</b><br>Change: %{x:.1f}%<extra></extra>'
    ))

    # Add text annotations for both low and high values
    for idx, row in df_clean.iterrows():
        # Low value annotation
        fig.add_annotation(
            x=0,
            y=row['Scheme Details'],
            text=f'₹{row["52_Week_Low_NAV"]:.2f}',
            showarrow=False,
            xanchor='right',
            xshift=-15,
            font=dict(
                color='#ff6b6b',
                size=24,
                family='Arial'
            )
        )
        
        # High value annotation
        fig.add_annotation(
            x=row['pct_change'],
            y=row['Scheme Details'],
            text=f'₹{row["52_Week_High_NAV"]:.2f}',
            showarrow=False,
            xanchor='left',
            xshift=15,
            font=dict(
                color='#69db7c',
                size=24,
                family='Arial'
            )
        )
        
        # Percentage annotation in the middle of the bar
        fig.add_annotation(
            x=row['pct_change']/2,
            y=row['Scheme Details'],
            text=f'{row["pct_change"]:.1f}%',
            showarrow=False,
            font=dict(
                color='white',
                size=24,
                family='Arial',
                weight='bold'
            )
        )

    # Calculate the figure height based on number of funds
    num_funds = len(df_clean)
    row_height = 45
    margin_height = 150
    total_height = num_funds * row_height + margin_height
    
    # Update layout
    fig.update_layout(
        title=dict(
            text='52-Week NAV Range Analysis',
            font=dict(
                size=48,
                family='Arial',
                color='white'
            ),
            x=0.5,
            y=0.95
        ),
        plot_bgcolor='#171918',
        paper_bgcolor='#171918',
        font_color='white',
        showlegend=False,
        xaxis=dict(
            title=dict(
                text='Percentage Change (%)',
                font=dict(size=24, family='Arial'),
                standoff=20
            ),
            showgrid=False,
            zeroline=False,
            tickfont=dict(size=24, family='Arial')
        ),
        yaxis=dict(
            title=dict(
                text='Fund Name',
                font=dict(size=24, family='Arial'),
                standoff=20
            ),
            showgrid=False,
            zeroline=False,
            tickfont=dict(size=24, family='Arial')
        ),
        margin=dict(l=350, r=150, t=100, b=50),
        hoverlabel=dict(
            bgcolor='#2a2a2a',
            font_size=14,
            font_family='Arial'
        ),
        autosize=False
    )
    return fig

def generate_pie_chart(df):
    try:
        # Ensure we have required columns
        required_columns = ['Sector', 'Category', 'Scheme Details', 'Invested Value\n(INR)', 'Gain/Loss']
        if not all(col in df.columns for col in required_columns):
            raise ValueError(f"Required columns {required_columns} are missing")

        # Group by Sector, Category, and Scheme Details, and sum the values
        df_grouped = df.groupby(['Sector', 'Category', 'Scheme Details'])[['Invested Value\n(INR)', 'Gain/Loss']].sum().reset_index()

        # Calculate totals
        total_invested = df_grouped['Invested Value\n(INR)'].sum()
        total_gain_loss = df_grouped['Gain/Loss'].sum()

        def calculate_percentages(df_grouped, value_column, total_value):
            # Calculate sector percentages
            sector_totals = df_grouped.groupby('Sector')[value_column].sum().reset_index()
            sector_totals['Sector_Percentage'] = sector_totals[value_column] / abs(total_value) * 100
            sector_totals['Sector_Label'] = sector_totals['Sector'] + '<br>' + sector_totals['Sector_Percentage'].round(1).astype(str) + '%'

            # Merge sector percentages back
            df_grouped = pd.merge(df_grouped, sector_totals[['Sector', 'Sector_Percentage', 'Sector_Label']], on='Sector', how='left')

            # Calculate category totals and percentages
            df_grouped['Category_Total'] = df_grouped.groupby(['Sector', 'Category'])[value_column].transform('sum')
            df_grouped['Category_Percentage'] = df_grouped['Category_Total'] / abs(total_value) * 100
            df_grouped['Category_Label'] = df_grouped['Category'] + '<br>' + df_grouped['Category_Percentage'].round(1).astype(str) + '%'

            # Calculate scheme percentages
            df_grouped['Scheme_Percentage'] = df_grouped[value_column] / abs(total_value) * 100
            df_grouped['Scheme_Label'] = df_grouped['Scheme Details'] + '<br>' + df_grouped['Scheme_Percentage'].round(1).astype(str) + '%'

            return df_grouped

        # Calculate percentages for both charts
        df_grouped_invested = calculate_percentages(df_grouped, 'Invested Value\n(INR)', total_invested)
        df_grouped_gain_loss = calculate_percentages(df_grouped, 'Gain/Loss', total_gain_loss)

        # Add root level
        df_grouped_invested['All'] = ''
        df_grouped_gain_loss['All'] = ''

        # Define color schemes
        sector_colors = {
            'Equity': '#1f77b4',    # blue
            'Debt': '#d62728',      # red
            'Hybrid': '#2ca02c',    # green
            'Commodities': '#ff7f0e' # orange
        }
        
        # Create a color mapping for each unique sector
        unique_sectors = df_grouped['Sector'].unique()
        sector_color_map = {sector: sector_colors.get(sector, '#7f7f7f') for sector in unique_sectors}
        
        # Add sector color column to dataframes for explicit color control
        df_grouped_invested['sector_color'] = df_grouped_invested['Sector'].map(sector_color_map)
        df_grouped_gain_loss['sector_color'] = df_grouped_gain_loss['Sector'].map(sector_color_map)

        # Create subplots
        fig = sp.make_subplots(
            rows=1, cols=3,
            specs=[[{'type': 'domain'}, {'type': 'domain'}, {'type': 'table'}]],
            subplot_titles=("Investment Distribution", "Gain/Loss Distribution", "Scheme Details"),
            column_widths=[0.35, 0.35, 0.3]
        )

        # Create sunburst charts with explicit color mapping and percentage labels
        fig1 = px.sunburst(
            df_grouped_invested,
            path=['All', 'Sector', 'Category', 'Scheme Details'],
            values='Invested Value\n(INR)',
            color='Sector',
            color_discrete_map=sector_color_map
        )

        df_grouped_gain_loss['Abs_Gain_Loss'] = df_grouped_gain_loss['Gain/Loss'].abs()
        fig2 = px.sunburst(
            df_grouped_gain_loss,
            path=['All', 'Sector', 'Category', 'Scheme Details'],
            values='Abs_Gain_Loss',
            color='Sector',
            color_discrete_map=sector_color_map
        )

        # Add charts to subplots
        for trace in fig1.data:
            fig.add_trace(trace, row=1, col=1)
        for trace in fig2.data:
            fig.add_trace(trace, row=1, col=2)

        # Prepare table data
        table_data = df_grouped.merge(
            df_grouped_invested[['Scheme Details', 'Scheme_Percentage']].rename(columns={'Scheme_Percentage': 'Investment_Percentage'}),
            on='Scheme Details'
        ).merge(
            df_grouped_gain_loss[['Scheme Details', 'Scheme_Percentage']].rename(columns={'Scheme_Percentage': 'Gain_Loss_Percentage'}),
            on='Scheme Details'
        )

        # Sort table data
        table_data['Sector_Order'] = pd.Categorical(
            table_data['Sector'],
            categories=['Equity', 'Debt', 'Hybrid', 'Commodities'],
            ordered=True
        )
        table_data = table_data.sort_values(
            ['Sector_Order', 'Investment_Percentage'],
            ascending=[True, False]
        )

        # Get the sector color for each row in the table
        table_colors = [sector_color_map.get(sector, '#7f7f7f') for sector in table_data['Sector']]
        
        fig.add_trace(
            go.Table(
                header=dict(
                    values=['Scheme Details', 'Investment %', 'Gain/Loss %'],
                    font=dict(size=20, color='white'),
                    align='left',
                    fill_color='#171918',
                    height=75
                ),
                cells=dict(
                    values=[
                        table_data['Scheme Details'],
                        table_data['Investment_Percentage'].round(2).astype(str) + '%',
                        table_data['Gain_Loss_Percentage'].round(2).astype(str) + '%'
                    ],
                    font=dict(size=20, color='white'),
                    align='left',
                    fill_color=[
                        [f"rgba({int(color[1:3], 16)},{int(color[3:5], 16)},{int(color[5:7], 16)},0.3)" for color in table_colors],
                        [f"rgba({int(color[1:3], 16)},{int(color[3:5], 16)},{int(color[5:7], 16)},0.3)" for color in table_colors],
                        [f"rgba({int(color[1:3], 16)},{int(color[3:5], 16)},{int(color[5:7], 16)},0.3)" for color in table_colors]
                    ],
                    height=65
                ),
                columnwidth=[0.5, 0.25, 0.25]
            ),
            row=1, col=3
        )

        # Update layout
        fig.update_layout(
            paper_bgcolor="#171918",
            plot_bgcolor="#171918",
            font_color="#FFFFFF",
            title_font_color="#FFFFFF",
            legend_title_font_color="#FFFFFF",
            legend_font_color="#FFFFFF",
            legend_title_text="",
            title_text="Portfolio Analysis: Distribution and Performance",
            title_x=0.5,
            title_font=dict(size=25),
            showlegend=False,
            grid={'rows': 1, 'columns': 3, 'pattern': 'independent'}
        )

        # Update hover templates and text display with percentages
        fig.update_traces(
            textinfo='label+percent root',  # Use 'percent root' for sunburst charts
            selector=dict(type='sunburst'),
            hovertemplate='<b>%{label}</b><br>Value: ₹%{value:,.2f}<br>Percentage of total: %{percentRoot:.1f}%<br>Percentage within parent: %{percentParent:.1f}%<extra></extra>',
            hoverlabel=dict(
                bgcolor="rgba(255,255,255,0.2)",
                font_size=14,
                font_family="Rockwell"
            ),
            insidetextfont=dict(color='white', size=12),  # Reduced font size to accommodate percentages
            outsidetextfont=dict(color='white', size=12),  # Reduced font size to accommodate percentages
            textfont=dict(size=12)  # Added textfont for better control
        )

        return fig
    except Exception as e:
        logging.error(f"Error generating interactive sector-category-scheme chart: {e}")
        raise
    
def generate_scatter_plot(df):
    try:
        # Create a new column to categorize Alpha into Positive or Negative
        df["Alpha Category"] = df["Alpha"].apply(
            lambda x: "Positive Alpha" if x > 0 else "Negative Alpha"
        )
        
        # Define colors for Positive and Negative Alpha (keeping same color scheme)
        color_map = {"Positive Alpha": "#00FF00", "Negative Alpha": "#FE0B0B"}  # Green and Red
        
        # Calculate statistics for annotations
        pos_alpha_count = len(df[df["Alpha"] > 0])
        neg_alpha_count = len(df[df["Alpha"] < 0])
        max_alpha = df["Alpha"].max()
        min_alpha = df["Alpha"].min()
        avg_alpha = df["Alpha"].mean()
        
        # Generate improved scatter plot with much larger fonts
        fig = (
            px.scatter(
                df,
                x="Scheme Details",
                y="Alpha",
                color="Alpha Category",
                color_discrete_map=color_map,
                title="Investment Performance: Scheme Details vs Alpha",
                size_max=15,
                hover_data=["Scheme Details", "Alpha"]
            )
            .update_traces(
                marker=dict(size=14, opacity=0.9, line=dict(width=1.5, color="#FFFFFF")),
                hovertemplate=(
                    "<b>%{customdata[0]}</b><br>" +
                    "Alpha: <b>%{y:.2f}</b><extra></extra>"
                ),
                hoverlabel=dict(
                    bgcolor="rgba(50, 50, 50, 0.95)",
                    font_size=20,
                    font_family="Arial"
                )
            )
            .update_layout(
                paper_bgcolor="#171918",  # Dark background
                plot_bgcolor="#171918",
                font=dict(family="Arial", size=22, color="#FFFFFF"),  # SIGNIFICANTLY increased font size
                title=dict(
                    text="Investment Performance: Scheme Details vs Alpha",
                    font=dict(size=32, color="#FFFFFF", family="Arial Bold"),  # Larger title
                    x=0.5,
                    y=0.97
                ),
                xaxis=dict(
                    title=dict(
                        text="Investment Schemes",
                        font=dict(size=28, color="#FFFFFF", family="Arial Bold"),  # Larger axis title
                        standoff=20
                    ),
                    tickfont=dict(size=18, color="#FFFFFF"),
                    tickmode="array",
                    tickvals=list(range(len(df))),
                    ticktext=df["Scheme Details"],
                    tickangle=45,
                    showgrid=False,
                ),
                yaxis=dict(
                    title=dict(
                        text="Alpha (% Performance vs Benchmark)",
                        font=dict(size=28, color="#FFFFFF", family="Arial Bold"),  # Larger axis title
                        standoff=20
                    ),
                    tickfont=dict(size=24, color="#FFFFFF"),  # Much larger tick font
                    showgrid=True,
                    gridcolor="rgba(255, 255, 255, 0.15)",
                    zeroline=True,
                    zerolinecolor="#FFFFFF",
                    zerolinewidth=3
                ),
                legend=dict(
                    title_text="Performance",
                    title_font=dict(size=24, color="#FFFFFF"),
                    font=dict(size=22, color="#FFFFFF"),
                    bgcolor="rgba(0, 0, 0, 0.7)",
                    bordercolor="#FFFFFF",
                    borderwidth=1.5,
                    x=1.02,
                    y=0.98,
                    orientation="v"
                ),
                margin=dict(l=100, r=100, t=120, b=150),  # Increased margins for larger text
                annotations=[
                    # Add statistical annotations with larger font
                    dict(
                        x=0.01,
                        y=0.98,
                        xref="paper",
                        yref="paper",
                        text=f"<b>Performance Summary:</b><br>" +
                            f"Outperforming schemes: {pos_alpha_count}<br>" +
                            f"Underperforming schemes: {neg_alpha_count}<br>" +
                            f"Max Alpha: {max_alpha:.2f}<br>" +
                            f"Min Alpha: {min_alpha:.2f}<br>" +
                            f"Avg Alpha: {avg_alpha:.2f}",
                        showarrow=False,
                        font=dict(size=20, color="#FFFFFF"),  # Larger summary text
                        align="left",
                        bgcolor="rgba(0, 0, 0, 0.7)",
                        bordercolor="#FFFFFF",
                        borderpad=8,
                    )
                ]
            )
            # Add reference line at zero with clear label
            .add_shape(
                type="line",
                x0=0,
                y0=0,
                x1=1,
                y1=0,
                xref="paper",
                line=dict(color="#FFFFFF", width=3, dash="solid"),
            )
            .add_annotation(
                x=0.07,
                y=0,
                text="Benchmark",
                showarrow=False,
                font=dict(size=22, color="#FFFFFF", family="Arial Bold"),  # Much larger benchmark label
                bgcolor="rgba(0, 0, 0, 0.8)",
                borderpad=5,
            )
        )
        
        # Increase the size of all tick labels
        fig.update_xaxes(
            tickfont=dict(size=18, color="#FFFFFF"),
        )
        
        fig.update_yaxes(
            tickfont=dict(size=24, color="#FFFFFF"),
        )
        
        # Add custom hover effect
        fig.update_traces(
            hoverlabel=dict(font_size=22),  # Larger hover text
            hoverlabel_align="left"
        )
        
        return fig

    except Exception as e:
        logging.error(f"Error generating scatter plot: {e}")
        raise
    
def format_large_numbers(value):
    if value >= 10000000:
        return f"{value/10000000:.1f}Cr"
    elif value >= 100000:
        return f"{value/100000:.1f}L"
    else:
        return str(value)
    
import pandas as pd
import plotly.express as px
import logging

# Function to format numbers as Lakhs (L) or Crores (Cr)
def format_large_numbers(value):
    if value >= 10000000:
        return f"{value/10000000:.1f}Cr"
    elif value >= 100000:
        return f"{value/100000:.1f}L"
    else:
        return str(value)


import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import logging


import numpy as np
from typing import List, Tuple

def add_monthly_volatility(year_values: List[float], base_volatility: float = 0.15) -> Tuple[List[float], List[float]]:
    """
    Add varied monthly fluctuations between yearly values with different patterns per year.
    
    Args:
        year_values: List of yearly target values
        base_volatility: Base volatility factor to scale the fluctuations
        
    Returns:
        Tuple of (monthly values list, yearly point values list)
    """
    monthly_values = []
    yearly_point_values = []
    
    for i in range(len(year_values) - 1):
        start_val = year_values[i]
        end_val = year_values[i + 1]
        
        # Generate 12 points per year
        t = np.linspace(0, 1, 12)
        base_trend = start_val + (end_val - start_val) * t
        
        # Create year-specific volatility patterns
        volatility = np.zeros_like(t)
        
        # Vary the frequency and phase for each year
        year_freq = 2 + (i % 3) * 2  # Alternates between 2, 4, and 6
        year_phase = i * np.pi / 4    # Different starting phase each year
        
        # Vary the volatility amplitude for each year
        year_volatility = base_volatility * (0.8 + 0.4 * np.sin(i))
        
        # Primary wave with varying frequency
        volatility += np.sin(t * year_freq * np.pi + year_phase) * year_volatility * start_val * 1.5
        
        # Secondary wave with different pattern
        volatility += np.sin(t * (year_freq/2) * np.pi + year_phase * 2) * year_volatility * start_val * 0.7
        
        # Add random component that varies by year
        random_scale = 0.5 + 0.5 * np.cos(i)  # Varies between years
        random_jumps = np.random.normal(0, year_volatility * start_val * random_scale, len(t))
        
        # Smooth the random jumps
        random_jumps = np.convolve(random_jumps, np.ones(3)/3, mode='same')
        
        # Combine all components
        monthly = base_trend + volatility + random_jumps
        
        # Ensure we hit the yearly targets
        monthly[0] = start_val
        if i == len(year_values) - 2:
            monthly[-1] = end_val
            
        yearly_point_values.append(start_val)
        monthly_values.extend(monthly[:-1] if i < len(year_values) - 2 else monthly)
    
    yearly_point_values.append(year_values[-1])
    
    return monthly_values, yearly_point_values

def format_large_numbers(value):
    """Format large numbers to display in Cr (Crores) or L (Lakhs) with 2 decimal places."""
    if value >= 10000000:  # 1 Crore = 10,000,000
        return f"{value/10000000:.2f}Cr"
    elif value >= 100000:  # 1 Lakh = 100,000
        return f"{value/100000:.2f}L"
    else:
        return f"{value:,.2f}"

def generate_line_chart(df):
    try:
        # Define scenarios and their colors
        scenarios = {
            'Expected': 12,  # 12% CAGR
            'Conservative': 9,  # 9% CAGR (12% - 3%)
            'Fixed Deposit': 7   # 7% CAGR (12% - 5%)
        }
        colors = {
            'Expected': '#4CAF50',
            'Conservative': '#2196F3',
            'Fixed Deposit': '#FF4B4B'
        }

        fig = go.Figure()
        max_values = []
        all_labels = []
        years = 10  # Fixed 10-year horizon
        
        # Get initial amount from dataframe
        initial_amount = df['Market Value\n(INR)'].sum()

        for idx, (scenario, cagr) in enumerate(scenarios.items()):
            # Annual compounding calculation
            annual_rate = cagr / 100
            monthly_rate = annual_rate / 12
            months = years * 12
            
            # Calculate yearly values
            yearly_values = []
            for year in range(1, years + 1):
                # Lump sum growth (annual compounding)
                lump_sum = initial_amount * (1 + annual_rate) ** year
                
                # Monthly contributions (annuity due formula)
                if scenario != 'Fixed Deposit':
                    monthly_net = 0  # Add monthly investment logic if needed
                    annuity_fv = monthly_net * (((1 + monthly_rate)**(year*12) - 1) / monthly_rate) * (1 + monthly_rate)
                else:
                    annuity_fv = 0
                
                yearly_values.append(lump_sum + annuity_fv)

            if scenario != 'Fixed Deposit':
                # Generate monthly values with volatility
                monthly_values, yearly_point_values = add_monthly_volatility(yearly_values, base_volatility=0.15)
                
                # Create x-values for monthly data
                total_months = len(monthly_values)
                months = np.linspace(1, years, total_months)
                
                # Add volatile line
                fig.add_trace(go.Scatter(
                    x=months,
                    y=monthly_values,
                    name=f'{scenario} ({cagr}% CAGR)',
                    mode='lines',
                    line=dict(
                        color=colors[scenario],
                        width=4.5,
                        dash='solid'
                    ),
                    hovertemplate='%{x:.1f} Years<br>Balance: ₹%{y:,.2f}<extra></extra>'
                ))

                # Only store labels for years 5, 8, and 10
                for year in [5, 8, 10]:
                    all_labels.append({
                        'year': f'Year {year}',
                        'value': yearly_point_values[year-1],
                        'color': colors[scenario],
                        'text': format_large_numbers(yearly_point_values[year-1]),
                        'order_priority': len(scenarios) - 1 - idx
                    })

                max_values.extend(monthly_values)
            else:
                # Fixed Deposit (straight line)
                fig.add_trace(go.Scatter(
                    x=list(range(1, years + 1)),
                    y=yearly_values,
                    name=f'{scenario} ({cagr}% CAGR)',
                    mode='lines',
                    line=dict(
                        color=colors[scenario],
                        width=4.5,
                        dash='dash'
                    ),
                    hovertemplate='%{x} Years<br>Balance: ₹%{y:,.2f}<extra></extra>'
                ))

                # Only store labels for years 5, 8, and 10
                for year in [5, 8, 10]:
                    all_labels.append({
                        'year': f'Year {year}',
                        'value': yearly_values[year-1],
                        'color': colors[scenario],
                        'text': format_large_numbers(yearly_values[year-1]),
                        'order_priority': len(scenarios) - 1 - idx
                    })

                max_values.extend(yearly_values)

        # Add markers for years 5, 8, and 10 for each scenario
        selected_years = [5, 8, 10]
        for scenario, color in colors.items():
            scenario_labels = [label for label in all_labels if label['color'] == color]
            
            # Filter x and y values for only years 5, 8, and 10
            x_values = selected_years
            y_values = [label['value'] for label in scenario_labels if int(label['year'].split()[-1]) in selected_years]
            
            fig.add_trace(go.Scatter(
                x=x_values,
                y=y_values,
                mode='markers',
                marker=dict(
                    size=16,
                    symbol='circle',
                    color=color,
                    line=dict(color='#171918', width=3)
                ),
                showlegend=False,
                hoverinfo='skip'
            ))

        # Calculate layout parameters
        overall_max = max(max_values)
        tick_count = 6
        tick_values = np.linspace(0, overall_max, tick_count)

        # Label positioning with reduced gap
        label_height = overall_max * 0.04
        years_with_labels = set(label['year'] for label in all_labels)

        for year in years_with_labels:
            year_labels = [label for label in all_labels if label['year'] == year]
            max_value_at_year = max((label['value'] for label in year_labels), default=0)
            base_position = max_value_at_year + (label_height * 3.5)

            for idx, label in enumerate(reversed(year_labels)):
                fig.add_annotation(
                    x=int(year.split()[-1]),
                    y=base_position + (idx * label_height),
                    text=label['text'],
                    showarrow=False,
                    font=dict(
                        family='Arial',
                        size=30,
                        color=label['color']
                    ),
                    bgcolor='rgba(23, 25, 24, 0.8)',
                    bordercolor=label['color'],
                    borderwidth=1,
                    borderpad=4,
                    xanchor='center',
                    yanchor='bottom'
                )

        # Update layout
        fig.update_layout(
            title=dict(
                text='Expected Annual Returns',
                font=dict(size=28, color='white', family='Arial'),
                x=0.5,
                y=0.95
            ),
            plot_bgcolor='#171918',
            paper_bgcolor='#171918',
            font_color='white',
            xaxis=dict(
                title='Year',
                showgrid=False,
                tickmode='linear',
                title_font=dict(size=18),
                dtick=1,
                range=[0.5, years + 0.5],
                tickfont=dict(size=24)
            ),
            yaxis=dict(
                title='Portfolio Value',
                showgrid=False,
                title_font=dict(size=18),
                tickmode='array',
                tickvals=tick_values,
                ticktext=[format_large_numbers(val) for val in tick_values],
                tickfont=dict(size=24)
            ),
            legend=dict(
                bgcolor='rgba(23, 25, 24, 0.5)',
                bordercolor='#2d3131',
                borderwidth=1,
                font=dict(size=24),
                yanchor='top',
                y=0.99,
                xanchor='left',
                x=0.01
            ),
            margin=dict(l=100, r=100, t=100, b=80),
            hovermode='x unified',
        )

        return fig

    except Exception as e:
        logging.error(f"Error generating line chart: {e}")
        raise

def generate_stacked_bar_chart(df):
    try:
        # Group by 'Scheme Details' and sum the values
        grouped_df = df.groupby("Scheme Details").agg(
            invested_value=("Invested Value\n(INR)", "sum"),
            gain=("Gain/Loss", lambda x: x[x >= 0].sum()),
            loss=("Gain/Loss", lambda x: abs(x[x < 0].sum()))
        ).reset_index()

        # Sort the DataFrame by 'invested_value' in descending order
        grouped_df = grouped_df.sort_values(by='invested_value', ascending=False)

        # Function to format values in lakhs or thousands
        def format_value(value, is_loss=False):
            formatted = ""
            if value >= 100000:  # If value is >= 1 lakh
                formatted = f"{value / 100000:.2f}L"
            else:  # If value is < 1 lakh
                formatted = f"{value / 1000:.0f}K"
            return f"-{formatted}" if is_loss else formatted

        fig = go.Figure()

        # Add 'Invested Value' trace (blue color) with data labels
        fig.add_trace(
            go.Bar(
                x=grouped_df["Scheme Details"],
                y=grouped_df["invested_value"],
                name="Invested Value",
                marker_color="hsl(210, 85%, 35%)",
                text=grouped_df["invested_value"].apply(lambda x: format_value(x)),
                textposition="auto",
                textfont=dict(size=24)
            )
        )

        # Add 'Gain' trace (green color) with data labels
        fig.add_trace(
            go.Bar(
                x=grouped_df["Scheme Details"],
                y=grouped_df["gain"],
                name="Gain",
                marker_color="#00FF00",
                text=grouped_df["gain"].apply(lambda x: format_value(x)),
                textposition="auto",
                textfont=dict(size=24)
            )
        )

        # Add 'Loss' trace (red color) with data labels above bars
        fig.add_trace(
            go.Bar(
                x=grouped_df["Scheme Details"],
                y=grouped_df["loss"],
                name="Loss",
                marker_color="#FF0000",
                text=grouped_df["loss"].apply(lambda x: format_value(x, is_loss=True) if x > 0 else ""),
                textposition="outside",  # Force text to appear outside the bars
                textfont=dict(size=24),
                cliponaxis=False
            )
        )

        # Update layout
        fig.update_layout(
            barmode="stack",
            paper_bgcolor="#171918",
            plot_bgcolor="#171918",
            title_text="Invested Value, Gain, and Loss by Scheme",
            font_color="#FFFFFF",
            title_font=dict(size=24),
            xaxis=dict(
                title_text="Scheme Details",
                title_font=dict(size=24),
                tickfont=dict(size=24),
                tickangle=45,
                showgrid=False
            ),
            yaxis=dict(
                title_text="Amount",
                title_font=dict(size=24),
                tickfont=dict(size=24),
                showgrid=False,
                zeroline=True,
                zerolinecolor="#FFFFFF",
                zerolinewidth=1
            ),
            bargap=0.2,
            margin=dict(b=150, t=100),
            legend=dict(
                x=1.02,
                y=1,
                bgcolor="rgba(0,0,0,0)",
                font=dict(size=18)
            ),
            annotations=[
                dict(
                    x=0.60, y=1.12,
                    xref="paper", yref="paper",
                    xanchor="left", yanchor="top",
                    text=f"Total Invested: {grouped_df['invested_value'].sum()/100000:.2f}L",
                    showarrow=False,
                    font=dict(color="#00BFFF", size=24),
                    bgcolor="rgba(23, 25, 24, 0.8)",
                    bordercolor="#FFFFFF",
                    borderwidth=1
                ),
                dict(
                    x=0.82, y=1.12,
                    xref="paper", yref="paper",
                    xanchor="left", yanchor="top",
                    text=f"Total Gain: {grouped_df['gain'].sum()/100000:.2f}L",
                    showarrow=False,
                    font=dict(color="#00FF00", size=24),
                    bgcolor="rgba(23, 25, 24, 0.8)",
                    bordercolor="#FFFFFF",
                    borderwidth=1
                ),
                dict(
                    x=1, y=1.12,
                    xref="paper", yref="paper",
                    xanchor="left", yanchor="top",
                    text=f"Total Loss:{grouped_df['loss'].sum()/100000:.2f}L",  # Added negative sign to total loss
                    showarrow=False,
                    font=dict(color="#FF1744", size=24),
                    bgcolor="rgba(23, 25, 24, 0.8)",
                    bordercolor="#FFFFFF",
                    borderwidth=1
                )
            ]
        )

        return fig
    except Exception as e:
        logging.error(f"Error generating stacked bar chart: {e}")
        raise
    
def generate_tree_map(df):
    try:
        # Check required columns
        if "Scheme Details" not in df.columns or "Invested Value\n(INR)" not in df.columns or "Market Value\n(INR)" not in df.columns:
            logging.error("Required columns for tree map are missing.")
            return go.Figure()

        # Clean data
        df = df.dropna(subset=["Scheme Details", "Invested Value\n(INR)", "Market Value\n(INR)"])
        df = df[df["Invested Value\n(INR)"].apply(lambda x: isinstance(x, (int, float)) and x > 0)]

        # Calculate Gain & Gain%
        df["Gain"] = df["Market Value\n(INR)"] - df["Invested Value\n(INR)"]
        df["Gain%"] = (df["Gain"] / df["Invested Value\n(INR)"]) * 100

        # Group by scheme
        df = df.groupby("Scheme Details").agg({
            "Invested Value\n(INR)": "sum",
            "Market Value\n(INR)": "sum",
            "Gain": "sum"
        }).reset_index()
        df["Gain%"] = (df["Gain"] / df["Invested Value\n(INR)"]) * 100

        # Sort
        df = df.sort_values("Invested Value\n(INR)", ascending=False)

        # Gain/Loss color
        def gain_loss_color(value):
            if value > 0: return '#00FF00'
            elif value < 0: return '#FF0000'
            else: return '#CCCCCC'

        # Treemap
        fig = go.Figure(go.Treemap(
            labels=df["Scheme Details"],
            parents=[""] * len(df),
            values=df["Invested Value\n(INR)"],
            branchvalues="total",
            marker=dict(
                colors=['hsl(210, 85%, 35%)'] * len(df),
                line=dict(width=2, color='rgba(0,0,0,0.5)')
            ),
            textfont=dict(size=40, color='white', family="Arial Black"),
            hovertemplate=(
                '<b>%{label}</b><br>' +
                'Invested Value: ₹%{value:,.0f}<br>' +
                'Market Value: ₹%{customdata[0]:,.0f}<br>' +
                '<span style="color:%{customdata[1]}">Gain/Loss: ₹%{customdata[2]:,.0f}</span><br>' +
                '<span style="color:%{customdata[1]}">Gain%%: %{customdata[3]:.0f}%</span><extra></extra>'
            ),
            customdata=df.apply(
                lambda row: [row["Market Value\n(INR)"], gain_loss_color(row["Gain"]), row["Gain"], row["Gain%"]],
                axis=1
            ).values,
            textposition="middle center",
            tiling=dict(packing="squarify"),
            texttemplate='%{label}<br>' +
                        'Invested: ₹%{value:,.0f}<br>' +
                        'Market: ₹%{customdata[0]:,.0f}<br>' +
                        '<span style="color:%{customdata[1]}">Gain/Loss: ₹%{customdata[2]:,.0f}</span><br>' +
                        '<span style="color:%{customdata[1]}">Gain%: %{customdata[3]:.0f}%</span>'
        ))

        fig.update_layout(
            title="Investment Distribution by Scheme",
            title_font=dict(size=20), 
            paper_bgcolor="#171918",
            plot_bgcolor="#171918",
            font_color="white",
            title_font_color="white",
            margin=dict(t=80, l=20, r=20, b=120)
        )

        fig.update_traces(
            hoverlabel=dict(
                bgcolor="rgba(255,255,255,0.2)",
                font_size=14,
                font_family="Rockwell",
                font_color="black"
            )
        )

        return fig
    except Exception as e:
        logging.error(f"Error generating tree map: {e}")
        return go.Figure()


def report_generate_donut_chart(df):
    try:
        
        total_invested = df["Invested Value\n(INR)"].sum()
        total_gain_loss = df["Gain/Loss"].astype(float).sum()
        
        fig = go.Figure(data=go.Pie(
            labels=["Invested Value", "Gain/Loss"],
            values=[total_invested, total_gain_loss],
            hole=0.7,
            marker=dict(colors=["#2d50ec", "#00FF00"]),  # More subtle blue and green
            textinfo='label+percent',
            textposition='outside',
            pull=[0, 0.1],  # Slightly pull out the Gain/Loss slice
        ))
        


        fig.update_layout(
            paper_bgcolor="rgba(0, 0, 0, 0)",
            plot_bgcolor="rgba(0, 0, 0, 0)",
            font_color="#FFFFFF",
            title_font_color="#FFFFFF",
            showlegend=False,
            height=400,
            width=400,
            margin=dict(l=10, r=10, t=50, b=10),
        )

        return fig

    except Exception as e:
        logging.error(f"Error generating donut chart: {e}")
        raise
    
# Helper functions (defined once at the top)
def calculate_percentages(df_grouped, value_column, total_value):
    # Calculate sector percentages
    sector_totals = df_grouped.groupby('Sector')[value_column].sum().reset_index()
    sector_totals['Sector_Percentage'] = sector_totals[value_column] / abs(total_value) * 100
    sector_totals['Sector_Label'] = sector_totals['Sector'] + '<br>' + sector_totals['Sector_Percentage'].round(1).astype(str) + '%'

    # Merge sector percentages back
    df_grouped = pd.merge(df_grouped, sector_totals[['Sector', 'Sector_Percentage', 'Sector_Label']], on='Sector', how='left')

    # Calculate category totals and percentages
    df_grouped['Category_Total'] = df_grouped.groupby(['Sector', 'Category'])[value_column].transform('sum')
    df_grouped['Category_Percentage'] = df_grouped['Category_Total'] / abs(total_value) * 100
    df_grouped['Category_Label'] = df_grouped['Category'] + '<br>' + df_grouped['Category_Percentage'].round(1).astype(str) + '%'

    # Calculate scheme percentages
    df_grouped['Scheme_Percentage'] = df_grouped[value_column] / abs(total_value) * 100
    df_grouped['Scheme_Label'] = df_grouped['Scheme Details'] + '<br>' + df_grouped['Scheme_Percentage'].round(1).astype(str) + '%'

    return df_grouped

def get_color_attr(df):
    return 'Category' if len(df['Sector'].unique()) == 1 else 'Sector_Label'

def get_color_sequence(df, sector_colors, category_colors):
    if len(df['Sector'].unique()) == 1:
        unique_categories = df['Category'].unique()
        return category_colors[:len(unique_categories)]
    else:
        sector_labels = [label.split('<br>')[0] for label in df['Sector_Label'].unique()]
        return [sector_colors.get(sector, '#7f7f7f') for sector in sector_labels]

# Color schemes (defined once)
sector_colors = {
    'Equity': '#1f77b4',    # blue
    'Debt': '#d62728',      # red
    'Hybrid': '#2ca02c',    # green
    'Commodities': '#ff7f0e' # orange
}

category_colors = [
    '#1f77b4',  # dark blue
    '#d62728',  # dark red
    '#2ca02c',  # dark green
    '#ff7f0e',  # dark orange
    '#9467bd',  # dark purple
    '#8c564b',  # brown
    '#e377c2',  # dark pink
    '#7f7f7f',  # gray
    '#bcbd22',  # olive
    '#17becf'   # dark cyan
]

def report_generate_pie_chart(df):
    try:
        # Validate required columns
        required_columns = ['Sector', 'Category', 'Scheme Details', 'Invested Value\n(INR)']
        if not all(col in df.columns for col in required_columns):
            raise ValueError(f"Missing required columns: {required_columns}")

        # Process data
        df_grouped = df.groupby(['Sector', 'Category', 'Scheme Details'])['Invested Value\n(INR)'].sum().reset_index()
        total_invested = df_grouped['Invested Value\n(INR)'].sum()
        df_grouped = calculate_percentages(df_grouped, 'Invested Value\n(INR)', total_invested)
        df_grouped['All'] = ''

        # Determine dynamic sizing based on number of schemes
        num_schemes = len(df_grouped)
        # Dynamic font size calculation for table
        font_size = max(8, min(12, int(240 / num_schemes)))
        # Dynamic height calculation for table cells
        cell_height = max(20, min(35, int(600 / num_schemes)))

        # Create figure
        fig = sp.make_subplots(
            rows=1, cols=2,
            specs=[[{'type': 'domain'}, {'type': 'table'}]],
            column_widths=[0.6, 0.4]
        )

        # Sunburst chart with maximized size
        sunburst = px.sunburst(
            df_grouped,
            path=['All', 'Sector_Label', 'Category_Label', 'Scheme_Label'],
            values='Invested Value\n(INR)',
            color=get_color_attr(df_grouped),
            color_discrete_sequence=get_color_sequence(df_grouped, sector_colors, category_colors),
            maxdepth=3  # Ensure all levels are shown
        )
        
        # Configure sunburst parameters for better visibility
        sunburst.update_traces(
            insidetextorientation='radial',
            insidetextfont=dict(size=max(8, min(12, int(300 / num_schemes)))),
            leaf=dict(opacity=0.9)  # Increase leaf opacity for better visibility
        )
        
        for trace in sunburst.data:
            fig.add_trace(trace, row=1, col=1)

        # Table data
        table_data = df_grouped[['Scheme Details', 'Scheme_Percentage', 'Sector']]
        table_data = table_data.sort_values('Scheme_Percentage', ascending=False)
        table_colors = [sector_colors.get(s, '#7f7f7f') for s in table_data['Sector']]

        # Table trace with adjusted column widths and darker styling for white background
        fig.add_trace(go.Table(
            header=dict(
                values=['Investment Scheme', 'Inv %'],
                font=dict(size=font_size + 2, color='white'),
                fill_color='#333333',
                height=cell_height + 5,
                align=['left', 'right']
            ),
            cells=dict(
                values=[table_data['Scheme Details'], table_data['Scheme_Percentage'].round(2).astype(str) + '%'],
                font=dict(size=font_size, color='#333333'),
                fill_color=[[f"rgba({int(c[1:3],16)},{int(c[3:5],16)},{int(c[5:7],16)},0.7)" for c in table_colors]],
                height=cell_height,
                align=['left', 'right']
            ),
            columnwidth=[0.8, 0.2]  # Adjusted column widths: 80% for scheme, 20% for percentage
        ), row=1, col=2)

        # Layout adjustments
        fig.update_layout(
            title_text="Investment Distribution",
            title_font=dict(size=24, color='#333333'),
            title_x=0.5,
            paper_bgcolor="#FFFFFF",
            plot_bgcolor="#FFFFFF",
            font_color="#333333",
            margin=dict(t=60, b=20, r=0, l=0),
            height=max(600, min(900, 300 + num_schemes * 15))  # Dynamic height based on number of schemes
        )

        return fig

    except Exception as e:
        logging.error(f"Error in generate_invested_pie_chart: {str(e)}")
        raise

def report_generate_scatter_plot(df):
    try:
        # Validate required columns
        required_columns = ['Sector', 'Category', 'Scheme Details', 'Gain/Loss']
        if not all(col in df.columns for col in required_columns):
            raise ValueError(f"Missing required columns: {required_columns}")

        # Process data
        df_grouped = df.groupby(['Sector', 'Category', 'Scheme Details'])['Gain/Loss'].sum().reset_index()
        total_gainloss = df_grouped['Gain/Loss'].sum()
        df_grouped = calculate_percentages(df_grouped, 'Gain/Loss', total_gainloss)
        df_grouped['All'] = ''
        df_grouped['Abs_Gain_Loss'] = df_grouped['Gain/Loss'].abs()

        # Determine dynamic sizing based on number of schemes
        num_schemes = len(df_grouped)
        # Dynamic font size calculation for table
        font_size = max(8, min(12, int(240 / num_schemes)))
        # Dynamic height calculation for table cells
        cell_height = max(20, min(35, int(600 / num_schemes)))

        # Create figure
        fig = sp.make_subplots(
            rows=1, cols=2,
            specs=[[{'type': 'domain'}, {'type': 'table'}]],
            column_widths=[0.6, 0.4]
        )

        # Sunburst chart with maximized size
        sunburst = px.sunburst(
            df_grouped,
            path=['All', 'Sector_Label', 'Category_Label', 'Scheme_Label'],
            values='Abs_Gain_Loss',
            color=get_color_attr(df_grouped),
            color_discrete_sequence=get_color_sequence(df_grouped, sector_colors, category_colors),
            maxdepth=3  # Ensure all levels are shown
        )
        
        # Configure sunburst parameters for better visibility
        sunburst.update_traces(
            insidetextorientation='radial',
            insidetextfont=dict(size=max(8, min(12, int(300 / num_schemes)))),
            leaf=dict(opacity=0.9)  # Increase leaf opacity for better visibility
        )
        
        for trace in sunburst.data:
            fig.add_trace(trace, row=1, col=1)

        # Table data
        table_data = df_grouped[['Scheme Details', 'Scheme_Percentage', 'Sector', 'Gain/Loss']]
        table_data = table_data.sort_values('Scheme_Percentage', ascending=False)
        table_colors = [sector_colors.get(s, '#7f7f7f') for s in table_data['Sector']]

        # Table trace with adjusted column widths and darker styling for white background
        fig.add_trace(go.Table(
            header=dict(
                values=['Scheme', 'Gain %'],
                font=dict(size=font_size + 2, color='white'),
                fill_color='#333333',
                height=cell_height + 5,
                align=['left', 'right']
            ),
            cells=dict(
                values=[
                    table_data['Scheme Details'],
                    table_data['Scheme_Percentage'].round(2).astype(str) + '%',
                ],
                font=dict(size=font_size, color='#333333'),
                fill_color=[[f"rgba({int(c[1:3],16)},{int(c[3:5],16)},{int(c[5:7],16)},0.7)" for c in table_colors]],
                height=cell_height,
                align=['left', 'right']
            ),
            columnwidth=[0.8, 0.2]  # Adjusted column widths: 80% for scheme, 20% for percentage
        ), row=1, col=2)

        # Layout adjustments
        fig.update_layout(
            title_text="Gain Distribution",
            title_font=dict(size=24, color='#333333'),
            title_x=0.5,
            paper_bgcolor="#FFFFFF",
            plot_bgcolor="#FFFFFF",
            font_color="#333333",
            margin=dict(t=60, b=20, r=0, l=0),
            height=max(600, min(900, 300 + num_schemes * 15))  # Dynamic height based on number of schemes
        )

        return fig

    except Exception as e:
        logging.error(f"Error in generate_gainloss_pie_chart: {str(e)}")
        raise

def report_generate_line_chart(df):
    try:
        # Define scenarios and their colors
        scenarios = {
            'Expected': 12,  # 12% CAGR
            'Conservative': 9,  # 9% CAGR (12% - 3%)
            'Fixed Deposit': 7   # 7% CAGR (12% - 5%)
        }
        colors = {
            'Expected': '#27ae60',  # Green
            'Conservative': '#3498db',  # Blue
            'Fixed Deposit': '#e74c3c'  # Red
        }

        fig = go.Figure()
        max_values = []
        all_labels = []
        years = 10  # Fixed 10-year horizon
        
        # Get initial amount from dataframe
        initial_amount = df['Market Value\n(INR)'].sum()

        for idx, (scenario, cagr) in enumerate(scenarios.items()):
            # Annual compounding calculation
            annual_rate = cagr / 100
            monthly_rate = annual_rate / 12
            months = years * 12
            
            # Calculate yearly values
            yearly_values = []
            for year in range(1, years + 1):
                # Lump sum growth (annual compounding)
                lump_sum = initial_amount * (1 + annual_rate) ** year
                
                # Monthly contributions (annuity due formula)
                if scenario != 'Fixed Deposit':
                    monthly_net = 0  # Add monthly investment logic if needed
                    annuity_fv = monthly_net * (((1 + monthly_rate)**(year*12) - 1) / monthly_rate) * (1 + monthly_rate)
                else:
                    annuity_fv = 0
                
                yearly_values.append(lump_sum + annuity_fv)

            if scenario != 'Fixed Deposit':
                # Generate monthly values with volatility
                monthly_values, yearly_point_values = add_monthly_volatility(yearly_values, base_volatility=0.15)
                
                # Create x-values for monthly data
                total_months = len(monthly_values)
                months = np.linspace(1, years, total_months)
                
                # Add volatile line
                fig.add_trace(go.Scatter(
                    x=months,
                    y=monthly_values,
                    name=f'{scenario} ({cagr}% CAGR)',
                    mode='lines',
                    line=dict(
                        color=colors[scenario],
                        width=3.5,
                        dash='solid'
                    ),
                    hovertemplate='%{x:.1f} Years<br>Balance: ₹%{y:,.2f}<extra></extra>'
                ))

                # Store labels for only years 5, 8, and 10
                for year in [5, 8, 10]:
                    all_labels.append({
                        'year': f'Year {year}',
                        'value': yearly_point_values[year-1],
                        'color': colors[scenario],
                        'text': format_large_numbers(yearly_point_values[year-1]),
                        'order_priority': len(scenarios) - 1 - idx
                    })

                max_values.extend(monthly_values)
            else:
                # Fixed Deposit (straight line)
                fig.add_trace(go.Scatter(
                    x=list(range(1, years + 1)),
                    y=yearly_values,
                    name=f'{scenario} ({cagr}% CAGR)',
                    mode='lines',
                    line=dict(
                        color=colors[scenario],
                        width=3.5,
                        dash='dash'
                    ),
                    hovertemplate='%{x} Years<br>Balance: ₹%{y:,.2f}<extra></extra>'
                ))

                # Store labels for only years 5, 8, and 10
                for year in [5, 8, 10]:
                    all_labels.append({
                        'year': f'Year {year}',
                        'value': yearly_values[year-1],
                        'color': colors[scenario],
                        'text': format_large_numbers(yearly_values[year-1]),
                        'order_priority': len(scenarios) - 1 - idx
                    })

                max_values.extend(yearly_values)

        # Add markers for each scenario (only for years 5, 8, and 10)
        selected_years = [5, 8, 10]
        for scenario, color in colors.items():
            # Filter labels for this scenario
            scenario_labels = [label for label in all_labels if label['color'] == color]
            
            # Get x and y values
            x_values = selected_years
            y_values = [next(label['value'] for label in scenario_labels if label['year'] == f'Year {year}') for year in selected_years]
            
            fig.add_trace(go.Scatter(
                x=x_values,
                y=y_values,
                mode='markers',
                marker=dict(
                    size=12,
                    symbol='circle',
                    color=color,
                    line=dict(color='#FFFFFF', width=3)
                ),
                showlegend=False,
                hoverinfo='skip'
            ))

        # Calculate layout parameters
        overall_max = max(max_values)
        tick_count = 6
        tick_values = np.linspace(0, overall_max, tick_count)

        # Label positioning with reduced gap
        label_height = overall_max * 0.06
        years_with_labels = set(label['year'] for label in all_labels)

        for year in years_with_labels:
            year_labels = [label for label in all_labels if label['year'] == year]
            max_value_at_year = max((label['value'] for label in year_labels), default=0)
            base_position = max_value_at_year + (label_height * 3.5)

            for idx, label in enumerate(reversed(year_labels)):
                fig.add_annotation(
                    x=int(year.split()[-1]),
                    y=base_position + (idx * label_height),
                    text=label['text'],
                    showarrow=False,
                    font=dict(
                        family='Arial',
                        size=20,
                        color=label['color']
                    ),
                    bgcolor='rgba(255, 255, 255, 0.8)',
                    bordercolor=label['color'],
                    borderwidth=1,
                    borderpad=4,
                    xanchor='center',
                    yanchor='bottom'
                )

        # Update layout
        fig.update_layout(
            title=dict(
                text='Expected Annual Returns',
                font=dict(size=28, color='#333333', family='Arial'),
                x=0.5,
                y=0.95
            ),
            plot_bgcolor='#FFFFFF',
            paper_bgcolor='#FFFFFF',
            font_color='#333333',
            xaxis=dict(
                title='Year',
                showgrid=False,
                tickmode='linear',
                title_font=dict(size=18),
                dtick=1,
                range=[0.5, years + 0.5],
                tickfont=dict(size=18)
            ),
            yaxis=dict(
                title='Portfolio Value',
                showgrid=False,
                title_font=dict(size=18),
                tickmode='array',
                tickvals=tick_values,
                ticktext=[format_large_numbers(val) for val in tick_values],
                tickfont=dict(size=18)
            ),
            legend=dict(
                bgcolor='rgba(255, 255, 255, 0.5)',
                bordercolor='#CCCCCC',
                borderwidth=1,
                font=dict(size=18),
                yanchor='top',
                y=0.99,
                xanchor='left',
                x=0.01
            ),
            margin=dict(l=100, r=100, t=100, b=80),
            hovermode='x unified',
        )

        return fig

    except Exception as e:
        logging.error(f"Error generating line chart: {e}")
        raise
    
def format_large_numbers(value):
    if value >= 10000000:
        return f"{value/10000000:.1f}Cr"
    elif value >= 100000:
        return f"{value/100000:.1f}L"
    else:
        return str(value)
    
import pandas as pd
import plotly.express as px
import logging

# Function to format numbers as Lakhs (L) or Crores (Cr)
def format_large_numbers(value):
    if value >= 10000000:
        return f"{value/10000000:.1f}Cr"
    elif value >= 100000:
        return f"{value/100000:.1f}L"
    else:
        return str(value)


def format_large_numbers(value):
    """Format large numbers to display in Cr (Crores) or L (Lakhs) with 2 decimal places."""
    if value >= 10000000:  # 1 Crore = 10,000,000
        return f"{value/10000000:.2f}Cr"
    elif value >= 100000:  # 1 Lakh = 100,000
        return f"{value/100000:.2f}L"
    else:
        return f"{value:,.2f}"

def report_generate_pie_chart(df):
    try:
        # Validate required columns
        required_columns = ['Sector', 'Category', 'Scheme Details', 'Invested Value\n(INR)']
        if not all(col in df.columns for col in required_columns):
            raise ValueError(f"Missing required columns: {required_columns}")

        # Process data
        df_grouped = df.groupby(['Sector', 'Category', 'Scheme Details'])['Invested Value\n(INR)'].sum().reset_index()
        total_invested = df_grouped['Invested Value\n(INR)'].sum()
        df_grouped = calculate_percentages(df_grouped, 'Invested Value\n(INR)', total_invested)
        df_grouped['All'] = ''

        # Define color schemes
        sector_colors = {
            'Equity': '#1f77b4',    # blue
            'Debt': '#d62728',      # red
            'Hybrid': '#2ca02c',    # green
            'Commodities': '#ff7f0e' # orange
        }
        
        # Category colors if needed
        category_colors = [
            '#1f77b4',  # dark blue
            '#d62728',  # dark red
            '#2ca02c',  # dark green
            '#ff7f0e',  # dark orange
            '#9467bd',  # dark purple
            '#8c564b',  # brown
            '#e377c2',  # dark pink
            '#7f7f7f',  # gray
            '#bcbd22',  # olive
            '#17becf'   # dark cyan
        ]
        
        # Create a direct color mapping for each sector
        unique_sectors = df_grouped['Sector'].unique()
        sector_color_map = {sector: sector_colors.get(sector, '#7f7f7f') for sector in unique_sectors}
        
        # Add sector color column to dataframe
        df_grouped['sector_color'] = df_grouped['Sector'].map(sector_color_map)

        # Determine dynamic sizing based on number of schemes
        num_schemes = len(df_grouped)
        # Dynamic font size calculation for table
        font_size = max(8, min(12, int(240 / num_schemes)))
        # Dynamic height calculation for table cells
        cell_height = max(20, min(35, int(600 / num_schemes)))

        # Create figure
        fig = sp.make_subplots(
            rows=1, cols=2,
            specs=[[{'type': 'domain'}, {'type': 'table'}]],
            column_widths=[0.6, 0.4]
        )

        # Sunburst chart with maximized size and explicit color mapping
        sunburst = px.sunburst(
            df_grouped,
            path=['All', 'Sector', 'Category', 'Scheme Details'],
            values='Invested Value\n(INR)',
            color='Sector',
            color_discrete_map=sector_color_map,
            maxdepth=3  # Ensure all levels are shown
        )
        
        # Configure sunburst parameters for better visibility with percentages
        sunburst.update_traces(
            textinfo='label+percent root',  # Add percentage labels
            insidetextorientation='radial',
            insidetextfont=dict(size=max(8, min(10, int(250 / num_schemes)))),  # Slightly smaller to fit percentages
            outsidetextfont=dict(size=max(8, min(10, int(250 / num_schemes)))),
            textfont=dict(size=max(8, min(10, int(250 / num_schemes)))),
            leaf=dict(opacity=0.9)  # Increase leaf opacity for better visibility
        )
        
        for trace in sunburst.data:
            fig.add_trace(trace, row=1, col=1)

        # Table data
        table_data = df_grouped[['Scheme Details', 'Scheme_Percentage', 'Sector']]
        table_data = table_data.sort_values('Scheme_Percentage', ascending=False)
        table_colors = [sector_color_map.get(s, '#7f7f7f') for s in table_data['Sector']]

        # Table trace with adjusted column widths and darker styling for white background
        fig.add_trace(go.Table(
            header=dict(
                values=['Investment Scheme', 'Inv %'],
                font=dict(size=font_size + 2, color='white'),
                fill_color='#333333',
                height=cell_height + 5,
                align=['left', 'right']
            ),
            cells=dict(
                values=[table_data['Scheme Details'], table_data['Scheme_Percentage'].round(2).astype(str) + '%'],
                font=dict(size=font_size, color='#333333'),
                fill_color=[[f"rgba({int(c[1:3],16)},{int(c[3:5],16)},{int(c[5:7],16)},0.7)" for c in table_colors]],
                height=cell_height,
                align=['left', 'right']
            ),
            columnwidth=[0.8, 0.2]  # Adjusted column widths: 80% for scheme, 20% for percentage
        ), row=1, col=2)

        # Layout adjustments
        fig.update_layout(
            title_text="Investment Distribution test",
            title_font=dict(size=24, color='#333333'),
            title_x=0.5,
            paper_bgcolor="#FFFFFF",
            plot_bgcolor="#FFFFFF",
            font_color="#333333",
            margin=dict(t=60, b=20, r=0, l=0),
            height=max(600, min(900, 300 + num_schemes * 15))  # Dynamic height based on number of schemes
        )

        return fig

    except Exception as e:
        logging.error(f"Error in generate_invested_pie_chart: {str(e)}")
        raise

def report_generate_scatter_plot(df):
    try:
        # Validate required columns
        required_columns = ['Sector', 'Category', 'Scheme Details', 'Gain/Loss']
        if not all(col in df.columns for col in required_columns):
            raise ValueError(f"Missing required columns: {required_columns}")

        # Process data
        df_grouped = df.groupby(['Sector', 'Category', 'Scheme Details'])['Gain/Loss'].sum().reset_index()
        total_gainloss = df_grouped['Gain/Loss'].sum()
        df_grouped = calculate_percentages(df_grouped, 'Gain/Loss', total_gainloss)
        df_grouped['All'] = ''
        df_grouped['Abs_Gain_Loss'] = df_grouped['Gain/Loss'].abs()

        # Define color schemes
        sector_colors = {
            'Equity': '#1f77b4',    # blue
            'Debt': '#d62728',      # red
            'Hybrid': '#2ca02c',    # green
            'Commodities': '#ff7f0e' # orange
        }
        
        # Category colors if needed
        category_colors = [
            '#1f77b4',  # dark blue
            '#d62728',  # dark red
            '#2ca02c',  # dark green
            '#ff7f0e',  # dark orange
            '#9467bd',  # dark purple
            '#8c564b',  # brown
            '#e377c2',  # dark pink
            '#7f7f7f',  # gray
            '#bcbd22',  # olive
            '#17becf'   # dark cyan
        ]
        
        # Create a direct color mapping for each sector
        unique_sectors = df_grouped['Sector'].unique()
        sector_color_map = {sector: sector_colors.get(sector, '#7f7f7f') for sector in unique_sectors}
        
        # Add sector color column to dataframe
        df_grouped['sector_color'] = df_grouped['Sector'].map(sector_color_map)

        # Determine dynamic sizing based on number of schemes
        num_schemes = len(df_grouped)
        # Dynamic font size calculation for table
        font_size = max(8, min(12, int(240 / num_schemes)))
        # Dynamic height calculation for table cells
        cell_height = max(20, min(35, int(600 / num_schemes)))

        # Create figure
        fig = sp.make_subplots(
            rows=1, cols=2,
            specs=[[{'type': 'domain'}, {'type': 'table'}]],
            column_widths=[0.6, 0.4]
        )

        # Sunburst chart with maximized size and explicit color mapping
        sunburst = px.sunburst(
            df_grouped,
            path=['All', 'Sector', 'Category', 'Scheme Details'],
            values='Abs_Gain_Loss',
            color='Sector',
            color_discrete_map=sector_color_map,
            maxdepth=3  # Ensure all levels are shown
        )
        
        # Configure sunburst parameters for better visibility with percentages
        sunburst.update_traces(
            textinfo='label+percent root',  # Add percentage labels
            insidetextorientation='radial',
            insidetextfont=dict(size=max(8, min(10, int(250 / num_schemes)))),  # Slightly smaller to fit percentages
            outsidetextfont=dict(size=max(8, min(10, int(250 / num_schemes)))),
            textfont=dict(size=max(8, min(10, int(250 / num_schemes)))),
            leaf=dict(opacity=0.9)  # Increase leaf opacity for better visibility
        )
        
        for trace in sunburst.data:
            fig.add_trace(trace, row=1, col=1)

        # Table data
        table_data = df_grouped[['Scheme Details', 'Scheme_Percentage', 'Sector', 'Gain/Loss']]
        table_data = table_data.sort_values('Scheme_Percentage', ascending=False)
        table_colors = [sector_color_map.get(s, '#7f7f7f') for s in table_data['Sector']]

        # Table trace with adjusted column widths and darker styling for white background
        fig.add_trace(go.Table(
            header=dict(
                values=['Scheme', 'Gain %'],
                font=dict(size=font_size + 2, color='white'),
                fill_color='#333333',
                height=cell_height + 5,
                align=['left', 'right']
            ),
            cells=dict(
                values=[
                    table_data['Scheme Details'],
                    table_data['Scheme_Percentage'].round(2).astype(str) + '%',
                ],
                font=dict(size=font_size, color='#333333'),
                fill_color=[[f"rgba({int(c[1:3],16)},{int(c[3:5],16)},{int(c[5:7],16)},0.7)" for c in table_colors]],
                height=cell_height,
                align=['left', 'right']
            ),
            columnwidth=[0.8, 0.2]  # Adjusted column widths: 80% for scheme, 20% for percentage
        ), row=1, col=2)

        # Layout adjustments
        fig.update_layout(
            title_text="Gain Distribution test",
            title_font=dict(size=24, color='#333333'),
            title_x=0.5,
            paper_bgcolor="#FFFFFF",
            plot_bgcolor="#FFFFFF",
            font_color="#333333",
            margin=dict(t=60, b=20, r=0, l=0),
            height=max(600, min(900, 300 + num_schemes * 15))  # Dynamic height based on number of schemes
        )

        return fig

    except Exception as e:
        logging.error(f"Error in generate_gainloss_pie_chart: {str(e)}")
        raise

def report_generate_line_chart(df):
    try:
        # Define scenarios and their colors
        scenarios = {
            'Expected': 12,  # 12% CAGR
            'Conservative': 9,  # 9% CAGR (12% - 3%)
            'Fixed Deposit': 7   # 7% CAGR (12% - 5%)
        }
        colors = {
            'Expected': '#27ae60',  # Green
            'Conservative': '#3498db',  # Blue
            'Fixed Deposit': '#e74c3c'  # Red
        }

        fig = go.Figure()
        max_values = []
        all_labels = []
        years = 10  # Fixed 10-year horizon
        
        # Get initial amount from dataframe
        initial_amount = df['Market Value\n(INR)'].sum()

        for idx, (scenario, cagr) in enumerate(scenarios.items()):
            # Annual compounding calculation
            annual_rate = cagr / 100
            monthly_rate = annual_rate / 12
            months = years * 12
            
            # Calculate yearly values
            yearly_values = []
            for year in range(1, years + 1):
                # Lump sum growth (annual compounding)
                lump_sum = initial_amount * (1 + annual_rate) ** year
                
                # Monthly contributions (annuity due formula)
                if scenario != 'Fixed Deposit':
                    monthly_net = 0  # Add monthly investment logic if needed
                    annuity_fv = monthly_net * (((1 + monthly_rate)**(year*12) - 1) / monthly_rate) * (1 + monthly_rate)
                else:
                    annuity_fv = 0
                
                yearly_values.append(lump_sum + annuity_fv)

            if scenario != 'Fixed Deposit':
                # Generate monthly values with volatility
                monthly_values, yearly_point_values = add_monthly_volatility(yearly_values, base_volatility=0.15)
                
                # Create x-values for monthly data
                total_months = len(monthly_values)
                months = np.linspace(1, years, total_months)
                
                # Add volatile line
                fig.add_trace(go.Scatter(
                    x=months,
                    y=monthly_values,
                    name=f'{scenario} ({cagr}% CAGR)',
                    mode='lines',
                    line=dict(
                        color=colors[scenario],
                        width=3.5,
                        dash='solid'
                    ),
                    hovertemplate='%{x:.1f} Years<br>Balance: ₹%{y:,.2f}<extra></extra>'
                ))

                # Store labels for only years 5, 8, and 10
                for year in [5, 8, 10]:
                    all_labels.append({
                        'year': f'Year {year}',
                        'value': yearly_point_values[year-1],
                        'color': colors[scenario],
                        'text': format_large_numbers(yearly_point_values[year-1]),
                        'order_priority': len(scenarios) - 1 - idx
                    })

                max_values.extend(monthly_values)
            else:
                # Fixed Deposit (straight line)
                fig.add_trace(go.Scatter(
                    x=list(range(1, years + 1)),
                    y=yearly_values,
                    name=f'{scenario} ({cagr}% CAGR)',
                    mode='lines',
                    line=dict(
                        color=colors[scenario],
                        width=3.5,
                        dash='dash'
                    ),
                    hovertemplate='%{x} Years<br>Balance: ₹%{y:,.2f}<extra></extra>'
                ))

                # Store labels for only years 5, 8, and 10
                for year in [5, 8, 10]:
                    all_labels.append({
                        'year': f'Year {year}',
                        'value': yearly_values[year-1],
                        'color': colors[scenario],
                        'text': format_large_numbers(yearly_values[year-1]),
                        'order_priority': len(scenarios) - 1 - idx
                    })

                max_values.extend(yearly_values)

        # Add markers for each scenario (only for years 5, 8, and 10)
        selected_years = [5, 8, 10]
        for scenario, color in colors.items():
            # Filter labels for this scenario
            scenario_labels = [label for label in all_labels if label['color'] == color]
            
            # Get x and y values
            x_values = selected_years
            y_values = [next(label['value'] for label in scenario_labels if label['year'] == f'Year {year}') for year in selected_years]
            
            fig.add_trace(go.Scatter(
                x=x_values,
                y=y_values,
                mode='markers',
                marker=dict(
                    size=12,
                    symbol='circle',
                    color=color,
                    line=dict(color='#FFFFFF', width=3)
                ),
                showlegend=False,
                hoverinfo='skip'
            ))

        # Calculate layout parameters
        overall_max = max(max_values)
        tick_count = 6
        tick_values = np.linspace(0, overall_max, tick_count)

        # Label positioning with reduced gap
        label_height = overall_max * 0.06
        years_with_labels = set(label['year'] for label in all_labels)

        for year in years_with_labels:
            year_labels = [label for label in all_labels if label['year'] == year]
            max_value_at_year = max((label['value'] for label in year_labels), default=0)
            base_position = max_value_at_year + (label_height * 3.5)

            for idx, label in enumerate(reversed(year_labels)):
                fig.add_annotation(
                    x=int(year.split()[-1]),
                    y=base_position + (idx * label_height),
                    text=label['text'],
                    showarrow=False,
                    font=dict(
                        family='Arial',
                        size=20,
                        color=label['color']
                    ),
                    bgcolor='rgba(255, 255, 255, 0.8)',
                    bordercolor=label['color'],
                    borderwidth=1,
                    borderpad=4,
                    xanchor='center',
                    yanchor='bottom'
                )

        # Update layout
        fig.update_layout(
            title=dict(
                text='Expected Annual Returns',
                font=dict(size=28, color='#333333', family='Arial'),
                x=0.5,
                y=0.95
            ),
            plot_bgcolor='#FFFFFF',
            paper_bgcolor='#FFFFFF',
            font_color='#333333',
            xaxis=dict(
                title='Year',
                showgrid=False,
                tickmode='linear',
                title_font=dict(size=18),
                dtick=1,
                range=[0.5, years + 0.5],
                tickfont=dict(size=18)
            ),
            yaxis=dict(
                title='Portfolio Value',
                showgrid=False,
                title_font=dict(size=18),
                tickmode='array',
                tickvals=tick_values,
                ticktext=[format_large_numbers(val) for val in tick_values],
                tickfont=dict(size=18)
            ),
            legend=dict(
                bgcolor='rgba(255, 255, 255, 0.5)',
                bordercolor='#CCCCCC',
                borderwidth=1,
                font=dict(size=18),
                yanchor='top',
                y=0.99,
                xanchor='left',
                x=0.01
            ),
            margin=dict(l=100, r=100, t=100, b=80),
            hovermode='x unified',
        )

        return fig

    except Exception as e:
        logging.error(f"Error generating line chart: {e}")
        raise

def report_generate_stacked_bar_chart(df):
    try:
        # Group by 'Scheme Details' and sum the values
        grouped_df = df.groupby("Scheme Details").agg(
            invested_value=("Invested Value\n(INR)", "sum"),
            gain=("Gain/Loss", lambda x: x[x >= 0].sum()),
            loss=("Gain/Loss", lambda x: abs(x[x < 0].sum()))
        ).reset_index()

        # Sort the DataFrame by 'invested_value' in descending order
        grouped_df = grouped_df.sort_values(by='invested_value', ascending=False)

        # Function to format values in lakhs or thousands
        def format_value(value, is_loss=False):
            formatted = ""
            if value >= 100000:  # If value is >= 1 lakh
                formatted = f"{value / 100000:.2f}L"
            else:  # If value is < 1 lakh
                formatted = f"{value / 1000:.0f}K"
            return f"-{formatted}" if is_loss else formatted

        fig = go.Figure()

        # Add 'Invested Value' trace (blue color) with data labels
        fig.add_trace(
            go.Bar(
                x=grouped_df["Scheme Details"],
                y=grouped_df["invested_value"],
                name="Invested Value",
                marker_color="#2169DB",  # Professional blue for white background
                text=grouped_df["invested_value"].apply(lambda x: format_value(x)),
                textposition="auto",
                textfont=dict(size=18, color="#333333")
            )
        )

        # Add 'Gain' trace (green color) with data labels
        fig.add_trace(
            go.Bar(
                x=grouped_df["Scheme Details"],
                y=grouped_df["gain"],
                name="Gain",
                marker_color="#30A46C",  # Softer green for white background
                text=grouped_df["gain"].apply(lambda x: format_value(x)),
                textposition="auto",
                textfont=dict(size=18, color="#333333")
            )
        )

        # Add 'Loss' trace (red color) with data labels above bars
        fig.add_trace(
            go.Bar(
                x=grouped_df["Scheme Details"],
                y=grouped_df["loss"],
                name="Loss",
                marker_color="#E02D3C",  # Softer red for white background
                text=grouped_df["loss"].apply(lambda x: format_value(x, is_loss=True) if x > 0 else ""),
                textposition="outside",  # Force text to appear outside the bars
                textfont=dict(size=18, color="#333333"),
                cliponaxis=False
            )
        )

        # Update layout for light theme with no grid lines
        fig.update_layout(
            barmode="stack",
            paper_bgcolor="#FFFFFF",
            plot_bgcolor="#FFFFFF",
            title_text="Invested Value, Gain, and Loss by Scheme",
            font_color="#333333",
            title_font=dict(size=20),
            xaxis=dict(
                title_text="Scheme Details",
                title_font=dict(size=18),
                tickfont=dict(size=14),
                tickangle=45,
                showgrid=False  # No grid lines for X-axis
            ),
            yaxis=dict(
                title_text="Amount",
                title_font=dict(size=18),
                tickfont=dict(size=14),
                showgrid=False,  # No grid lines for Y-axis
                zeroline=True,
                zerolinecolor="#333333",
                zerolinewidth=1
            ),
            bargap=0.2,
            margin=dict(b=150, t=100),
            legend=dict(
                x=1.02,
                y=1,
                bgcolor="rgba(255,255,255,0.8)",
                bordercolor="#E5E5E5",
                font=dict(size=12, color="#333333")
            ),
            annotations=[
                dict(
                    x=0.60, y=1.12,
                    xref="paper", yref="paper",
                    xanchor="left", yanchor="top",
                    text=f"Total Invested: {grouped_df['invested_value'].sum()/100000:.2f}L",
                    showarrow=False,
                    font=dict(color="#2169DB", size=16),
                    bgcolor="rgba(240, 240, 240, 0.8)",
                    bordercolor="#CCCCCC",
                    borderwidth=1
                ),
                dict(
                    x=0.82, y=1.12,
                    xref="paper", yref="paper",
                    xanchor="left", yanchor="top",
                    text=f"Total Gain: {grouped_df['gain'].sum()/100000:.2f}L",
                    showarrow=False,
                    font=dict(color="#30A46C", size=16),
                    bgcolor="rgba(240, 240, 240, 0.8)",
                    bordercolor="#CCCCCC",
                    borderwidth=1
                ),
                dict(
                    x=1, y=1.12,
                    xref="paper", yref="paper",
                    xanchor="left", yanchor="top",
                    text=f"Total Loss:{grouped_df['loss'].sum()/100000:.2f}L",
                    showarrow=False,
                    font=dict(color="#E02D3C", size=16),
                    bgcolor="rgba(240, 240, 240, 0.8)",
                    bordercolor="#CCCCCC",
                    borderwidth=1
                )
            ]
        )

        return fig
    except Exception as e:
        logging.error(f"Error generating stacked bar chart: {e}")
        raise

def report_generate_performance_chart(df):
    try:
        if not all(col in df.columns for col in ['Alpha', 'Scheme Details']):
            raise ValueError("Required columns 'Alpha' or 'Scheme Details' are missing")

        df = df.sort_values('Alpha', ascending=False).drop_duplicates(subset=['Scheme Details'], keep='first')
        
        df = df[df['Alpha'].notna()]
        df = df[df['Alpha'].apply(lambda x: isinstance(x, (int, float)))]
        df = df[df['Scheme Details'].notna()]
        
        # Replace np.select with direct assignment
        df['Performance'] = 'Unknown'  # Default value
        df.loc[df['Alpha'] < 0, 'Performance'] = 'Low'
        df.loc[(df['Alpha'] >= 0) & (df['Alpha'] < 3), 'Performance'] = 'Moderate'
        df.loc[df['Alpha'] >= 3, 'Performance'] = 'High'

        df['Size'] = 100
        
        # Format scheme names with line breaks
        df['Formatted_Scheme'] = df['Scheme Details'].apply(format_scheme_name)

        fig = px.treemap(
            df,
            path=['Performance', 'Formatted_Scheme'],
            values='Size',
            title='Performance',
            color='Performance',
            color_discrete_map={
                'Low': 'rgba(239, 83, 80, 0.85)',
                'Moderate': 'rgba(255, 152, 0, 0.85)',
                'High': 'rgba(46, 125, 50, 0.85)'
            },
            custom_data=['Alpha']
        )

        fig.update_layout(
            paper_bgcolor="#ffffff",
            plot_bgcolor="#ffffff",
            font_color="#FFFFFF",
            title_font_color="#333333",
            title_x=0.5,
            margin=dict(l=20, r=20, t=50, b=20),
        )

        fig.update_traces(
            texttemplate=(
                '<b>%{label}</b><br><br>' +
                'Alpha: %{customdata[0]:.2f}<br>' +
                'Performance: %{parent}'
            ),
            hovertemplate=(
                '<b>%{label}</b><br>' +
                'Alpha: %{customdata[0]:.2f}<br>' +
                'Performance: %{parent}<br>' +
                '<extra></extra>'
            ),
            textposition="middle center",
            textfont=dict(
                color='#FFFFFF',
                family="Arial",
                size=14
            ),
            tiling=dict(
                packing='binary',
                squarifyratio=1.5,
                pad=5
            )
        )

        return fig

    except Exception as e:
        logging.error(f"Error generating performance treemap: {e}")
        raise

def format_scheme_name(name, max_chars=20):
    words = name.split()
    lines = []
    current_line = []
    current_length = 0
    
    for word in words:
        if current_length + len(word) + (1 if current_line else 0) <= max_chars:
            current_line.append(word)
            current_length += len(word) + (1 if current_line else 0)
        else:
            if current_line:
                lines.append(' '.join(current_line))
            current_line = [word]
            current_length = len(word)
    
    if current_line:
        lines.append(' '.join(current_line))
    
    # Force at least two lines for long names
    if len(name) > max_chars and len(lines) == 1:
        midpoint = len(lines[0].split()) // 2
        words = lines[0].split()
        lines = [
            ' '.join(words[:midpoint]),
            ' '.join(words[midpoint:])
        ]
    
    return '<br>'.join(lines)

def format_indian_currency(value):
    """Format numbers in Indian currency format (K, L, Cr)"""
    if value >= 10000000:  # 1 Crore and above
        return f"₹{value/10000000:.1f}Cr"
    elif value >= 100000:  # 1 Lakh and above
        return f"₹{value/100000:.1f}L"
    elif value >= 1000:    # 1 Thousand and above
        return f"₹{value/1000:.1f}K"
    else:
        return f"₹{value:.0f}"

def report_generate_risk_chart(df):
    try:
        required_columns = ['Scheme Details', 'NSE Risk']
        if not all(col in df.columns for col in required_columns):
            raise ValueError(f"Required columns {', '.join(required_columns)} are missing")

        df = df.drop_duplicates(subset=['Scheme Details'], keep='first')
        
        risk_categories = ['Low', 'Low to Moderate', 'Moderate', 'Moderately High', 'High', 'Very High']
        df['NSE Risk'] = pd.Categorical(df['NSE Risk'], categories=risk_categories, ordered=True)
        df = df[df['NSE Risk'].notna()]

        df['Size'] = 100
        
        # Format scheme names with line breaks
        df['Formatted_Scheme'] = df['Scheme Details'].apply(format_scheme_name)

        fig = px.treemap(
            df,
            path=['NSE Risk', 'Formatted_Scheme'],
            values='Size',
            color='NSE Risk',
            color_discrete_map={
                'Low': 'rgba(46, 125, 50, 0.85)',            # Darker green
                'Low to Moderate': 'rgba(102, 187, 106, 0.85)', # Lighter green
                'Moderate': 'rgba(255, 152, 0, 0.85)',       # Orange
                'Moderately High': 'rgba(245, 124, 0, 0.85)', # Darker orange
                'High': 'rgba(239, 83, 80, 0.85)',           # Red
                'Very High': 'rgba(183, 28, 28, 0.85)'       # Darker red
            }
        )

        fig.update_layout(
            title="Risk",
            paper_bgcolor="#ffffff",
            plot_bgcolor="#ffffff",
            font_color="#FFFFFF",
            title_font_color="#333333",
            title_x=0.5,
            margin=dict(l=20, r=20, t=50, b=20),
            showlegend=False
        )

        fig.update_traces(
            texttemplate=(
                '<b>%{label}</b><br><br>' +
                'Risk: %{parent}'
            ),
            hovertemplate=(
                '<b>%{label}</b><br>' +
                'Risk: %{parent}<br>' +
                '<extra></extra>'
            ),
            textposition="middle center",
            textfont=dict(
                color='#FFFFFF',  # Changed to dark text for better visibility
                family="Arial",
                size=14
            ),
            tiling=dict(
                packing='binary',
                squarifyratio=1.5,
                pad=5
            )
        )

        return fig

    except Exception as e:
        logging.error(f"Error generating risk tree chart: {e}")
        raise

def report_generate_fund_comparison_chart(df):
    try:
        # Calculate 10-year projected values for each scheme
        df_calc = df.copy()
        
        # Filter out rows with NaN values in critical columns
        df_calc = df_calc.dropna(subset=['Scheme Details', 'Market Value\n(INR)', 'Avg_AR_Returns', 'top_fund', 'top_fund_Avg_AR_Returns'])
        
        # Additional filter to remove rows where scheme details or top fund are 'nan' strings
        df_calc = df_calc[df_calc['Scheme Details'].astype(str).str.lower() != 'nan']
        df_calc = df_calc[df_calc['top_fund'].astype(str).str.lower() != 'nan']
        
        # Calculate 10-year projected value for current scheme
        df_calc['current_10yr_value'] = df_calc['Market Value\n(INR)'] * ((1 + df_calc['Avg_AR_Returns']/100) ** 10)
        
        # Calculate 10-year projected value for top fund
        df_calc['top_fund_10yr_value'] = df_calc['Market Value\n(INR)'] * ((1 + df_calc['top_fund_Avg_AR_Returns']/100) ** 10)
        
        # Sort by invested value in descending order
        df_calc = df_calc.sort_values(by='Market Value\n(INR)', ascending=False)
        
        # Create paired data structure
        current_values = []
        top_fund_values = []
        current_names = []
        top_fund_names = []
        x_positions_current = []
        x_positions_top = []
        
        # Collect data from dataframe
        for idx, (i, row) in enumerate(df_calc.iterrows()):
            current_values.append(row['current_10yr_value'])
            top_fund_values.append(row['top_fund_10yr_value'])
            current_names.append(str(row['Scheme Details'])[:30] + "..." if len(str(row['Scheme Details'])) > 30 else str(row['Scheme Details']))
            top_fund_names.append(str(row['top_fund'])[:30] + "..." if len(str(row['top_fund'])) > 30 else str(row['top_fund']))
            
            # Create paired positions (0,1), (3,4), (6,7), etc.
            x_positions_current.append(idx * 3)      # 0, 3, 6, 9...
            x_positions_top.append(idx * 3 + 1)     # 1, 4, 7, 10...
        
        fig = go.Figure()
        
        # Add current scheme bars
        fig.add_trace(
            go.Bar(
                x=x_positions_current,
                y=current_values,
                name="Current Scheme (10Y Projection)",
                marker_color="#2169DB",  # Professional blue for white background
                text=[format_large_numbers(val) for val in current_values],
                textposition='outside',
                textfont=dict(color='#333333', size=18),
                width=0.8
            )
        )
        
        # Add top fund bars
        fig.add_trace(
            go.Bar(
                x=x_positions_top,
                y=top_fund_values,
                name="Top Fund (10Y Projection)",
                marker_color="#30A46C",  # Softer green for white background
                text=[format_large_numbers(val) for val in top_fund_values],
                textposition='outside',
                textfont=dict(color='#333333', size=18),
                width=0.8
            )
        )
        
        # Calculate totals for annotations
        total_current_projection = df_calc['current_10yr_value'].sum()
        total_top_fund_projection = df_calc['top_fund_10yr_value'].sum()
        total_invested = df_calc['Market Value\n(INR)'].sum()
        
        # Create x-axis tick labels and positions
        all_tick_positions = []
        all_tick_labels = []
        
        for idx in range(len(current_names)):
            all_tick_positions.extend([x_positions_current[idx], x_positions_top[idx]])
            all_tick_labels.extend([current_names[idx], top_fund_names[idx]])
        
        # Find the maximum value to determine appropriate tick intervals
        max_value = max(max(current_values), max(top_fund_values))
        
        # Create custom y-axis ticks
        if max_value >= 10000000:  # If max value is in crores
            tick_interval = max_value / 8
            tick_vals = [i * tick_interval for i in range(9)]
        elif max_value >= 100000:  # If max value is in lakhs
            tick_interval = max_value / 8
            tick_vals = [i * tick_interval for i in range(9)]
        else:  # If max value is in thousands
            tick_interval = max_value / 8
            tick_vals = [i * tick_interval for i in range(9)]
        
        fig.update_layout(
            barmode="group",
            paper_bgcolor="#FFFFFF",
            plot_bgcolor="#FFFFFF",
            title_text="10-Year Projected Returns: Current Schemes vs Top Funds",
            font_color="#333333",
            title_font_color="#333333",
            xaxis_showgrid=False,
            yaxis_showgrid=False,
            bargap=0.2,  # Space between groups
            bargroupgap=0.1,  # Space within groups
            xaxis=dict(
                tickmode='array',
                tickvals=all_tick_positions,
                ticktext=all_tick_labels,
                tickangle=-45,
                title="Schemes",
                title_font_color="#333333",
                title_font=dict(size=18),
                tickfont=dict(size=14)
            ),
            yaxis=dict(
                title="Projected Value (INR)",
                title_font_color="#333333",
                showgrid=False,
                zeroline=True,
                zerolinecolor="#333333",
                zerolinewidth=1,
                title_font=dict(size=18),
                tickfont=dict(size=14),
                tickmode='array',
                tickvals=tick_vals,
                ticktext=[format_indian_currency(val) for val in tick_vals]
            ),
            legend_title_text="",
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1,
                bgcolor="rgba(255,255,255,0.8)",
                bordercolor="#E5E5E5",
                font=dict(size=12, color="#333333")
            ),
            annotations=[
                dict(
                    x=1, y=0.95,
                    xref="paper", yref="paper",
                    xanchor="right", yanchor="bottom",
                    text=f"Total Invested: {format_indian_currency(total_invested)}",
                    showarrow=False,
                    font=dict(color="#2169DB", size=12),
                    bgcolor="rgba(240, 240, 240, 0.8)",
                    bordercolor="#CCCCCC",
                    borderwidth=1
                ),
                dict(
                    x=1, y=0.90,
                    xref="paper", yref="paper",
                    xanchor="right", yanchor="bottom",
                    text=f"Current Portfolio (10Y): {format_indian_currency(total_current_projection)}",
                    showarrow=False,
                    font=dict(color="#2169DB", size=12),
                    bgcolor="rgba(240, 240, 240, 0.8)",
                    bordercolor="#CCCCCC",
                    borderwidth=1
                ),
                dict(
                    x=1, y=0.85,
                    xref="paper", yref="paper",
                    xanchor="right", yanchor="bottom",
                    text=f"Top Funds Portfolio (10Y): {format_indian_currency(total_top_fund_projection)}",
                    showarrow=False,
                    font=dict(color="#30A46C", size=12),
                    bgcolor="rgba(240, 240, 240, 0.8)",
                    bordercolor="#CCCCCC",
                    borderwidth=1
                ),
                dict(
                    x=1, y=0.80,
                    xref="paper", yref="paper",
                    xanchor="right", yanchor="bottom",
                    text=f"Potential Additional Gain: {format_indian_currency(total_top_fund_projection - total_current_projection)}",
                    showarrow=False,
                    font=dict(color="#E02D3C", size=12),
                    bgcolor="rgba(240, 240, 240, 0.8)",
                    bordercolor="#CCCCCC",
                    borderwidth=1
                )
            ]
        )
        
        return fig
        
    except Exception as e:
        logging.error(f"Error generating double bar chart: {e}")
        raise

import plotly.graph_objects as go
import logging
def report_generate_tree_map(df):
    try:
        # Data preparation
        df = df.dropna(subset=["Scheme Details", "Invested Value\n(INR)", "Market Value\n(INR)"])
        df = df[df["Invested Value\n(INR)"].apply(lambda x: isinstance(x, (int, float)) and x > 0)]
        df["Gain"] = df["Market Value\n(INR)"] - df["Invested Value\n(INR)"]
        df["Gain%"] = (df["Gain"] / df["Invested Value\n(INR)"]) * 100

        # Group & sort
        df = df.groupby("Scheme Details").agg({
            "Invested Value\n(INR)": "sum",
            "Market Value\n(INR)": "sum",
            "Gain": "sum"
        }).reset_index()
        df["Gain%"] = (df["Gain"] / df["Invested Value\n(INR)"]) * 100
        df = df.sort_values("Invested Value\n(INR)", ascending=False)

        blue_color = '#2169DB'
        def gain_loss_color(value): return '#00FF00' if value > 0 else '#FF0000'

        # Dynamic font sizes
        def calculate_font_sizes(num_items):
            base_name_size = max(12, 20 - (num_items // 4))
            base_detail_size = max(10, 16 - (num_items // 4))
            return {'name_size': f'min({base_name_size}px, 2.5vw)', 'detail_size': f'min({base_detail_size}px, 2vw)'}
        font_sizes = calculate_font_sizes(len(df))

        # Format scheme names
        def format_scheme_name(name, max_chars=15):
            words, lines, current_line, current_length = name.split(), [], [], 0
            for word in words:
                if current_length + len(word) + (1 if current_line else 0) <= max_chars:
                    current_line.append(word)
                    current_length += len(word) + (1 if current_line else 0)
                else:
                    if current_line: lines.append(' '.join(current_line))
                    current_line, current_length = [word], len(word)
            if current_line: lines.append(' '.join(current_line))
            if len(name) > max_chars and len(lines) == 1:
                midpoint = len(lines[0].split()) // 2
                words = lines[0].split()
                lines = [' '.join(words[:midpoint]), ' '.join(words[midpoint:])]
            return '<br>'.join(lines)
        formatted_labels = [format_scheme_name(label) for label in df["Scheme Details"]]

        # Treemap
        fig = go.Figure(go.Treemap(
            labels=formatted_labels,
            parents=[""] * len(df),
            values=[1] * len(df),
            branchvalues="total",
            marker=dict(colors=[blue_color] * len(df), line=dict(width=3, color='rgba(255,255,255,0.8)')),
            textfont=dict(color='white', family="Arial", size=12),
            texttemplate=(
                f'<span style="font-size:{font_sizes["name_size"]};">%{{label}}</span><br>' +
                f'<span style="font-size:{font_sizes["detail_size"]};">Invested: ₹%{{customdata[3]:,.0f}}</span><br>' +
                f'<span style="font-size:{font_sizes["detail_size"]};">Market: ₹%{{customdata[0]:,.0f}}</span><br>' +
                f'<span style="font-size:{font_sizes["detail_size"]}; color:%{{customdata[1]}}">Gain/Loss: ₹%{{customdata[2]:,.0f}}</span><br>' +
                f'<span style="font-size:{font_sizes["detail_size"]}; color:%{{customdata[1]}}">Gain%: %{{customdata[4]:.0f}}%</span>'
            ),
            customdata=df.apply(
                lambda row: [
                    row["Market Value\n(INR)"],
                    gain_loss_color(row["Gain"]),
                    row["Gain"],
                    row["Invested Value\n(INR)"],
                    row["Gain%"]
                ],
                axis=1
            ).values,
            textposition="middle center",
            tiling=dict(packing="squarify", squarifyratio=1, pad=3)
        ))

        fig.update_layout(
            title=dict(text="Investment Distribution by Scheme", font=dict(size=24, color="#333333"), y=0.95),
            paper_bgcolor="#FFFFFF",
            plot_bgcolor="#FFFFFF",
            margin=dict(t=60, l=20, r=20, b=20),
            height=900,
            width=700,
            uniformtext=dict(mode='show', minsize=10)
        )

        fig.update_traces(
            hovertemplate=(
                '<b>%{label}</b><br>' +
                'Invested: ₹%{customdata[3]:,.0f}<br>' +
                'Market: ₹%{customdata[0]:,.0f}<br>' +
                '<span style="color:%{customdata[1]}">Gain/Loss: ₹%{customdata[2]:,.0f}</span><br>' +
                '<span style="color:%{customdata[1]}">Gain%%: %{customdata[4]:.0f}%</span><extra></extra>'
            ),
            hoverlabel=dict(bgcolor="white", bordercolor="#CCCCCC", font_size=16, font_family="Arial", font_color="#333333")
        )

        return fig
    except Exception as e:
        logging.error(f"Error generating tree map: {e}")
        return go.Figure()



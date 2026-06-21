import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.express as px


st.set_page_config(page_title="Portfolio Analyzer", layout="wide")

st.title("📊 Portfolio Analyzer")
st.write("Enter your stocks, shares, and average costs to analyze your portfolio.")


def get_close_prices(data, tickers):
    if data.empty:
        return pd.DataFrame()

    if isinstance(data.columns, pd.MultiIndex):
        close_prices = data["Close"]
    else:
        close_prices = data["Close"]

    if isinstance(close_prices, pd.Series):
        close_prices = close_prices.to_frame(name=tickers[0])

    close_prices = close_prices.dropna(axis=1, how="all")
    close_prices = close_prices.ffill()

    return close_prices


def parse_tickers(text):
    return [ticker.strip().upper() for ticker in text.split(",") if ticker.strip()]


def parse_numbers(text):
    return [float(value.strip()) for value in text.split(",") if value.strip()]


def format_money(value):
    return f"${value:,.2f}"


def format_percent(value):
    return f"{value:.2f}%"


st.sidebar.header("Portfolio Input")

tickers_input = st.sidebar.text_input(
    "Enter stock tickers separated by commas",
    "AAPL, MSFT, NVDA"
)

shares_input = st.sidebar.text_input(
    "Enter shares separated by commas",
    "5, 3, 2"
)

average_cost_input = st.sidebar.text_input(
    "Enter average costs separated by commas",
    "180, 330, 450"
)

period = st.sidebar.selectbox(
    "Choose time period",
    ["1mo", "3mo", "6mo", "1y", "2y", "5y"],
    index=3
)


if st.sidebar.button("Analyze Portfolio"):
    try:
        tickers = parse_tickers(tickers_input)
        shares = parse_numbers(shares_input)
        average_costs = parse_numbers(average_cost_input)

        if len(tickers) != len(shares) or len(tickers) != len(average_costs):
            st.error("Tickers, shares, and average costs must all have the same amount of items.")
            st.stop()

        st.info("Loading stock data...")

        stock_data = yf.download(
            tickers,
            period=period,
            auto_adjust=True,
            progress=False
        )

        if stock_data.empty:
            st.error("No stock data found. Check your tickers.")
            st.stop()

        close_prices = get_close_prices(stock_data, tickers)

        if close_prices.empty:
            st.error("Could not find closing price data.")
            st.stop()

        valid_tickers = list(close_prices.columns)
        latest_prices = close_prices.iloc[-1]

        portfolio_rows = []

        for ticker, share, avg_cost in zip(tickers, shares, average_costs):
            if ticker in valid_tickers:
                current_price = latest_prices[ticker]
                cost_basis = share * avg_cost
                market_value = share * current_price
                profit_loss = market_value - cost_basis
                total_return = (profit_loss / cost_basis) * 100 if cost_basis != 0 else 0

                portfolio_rows.append({
                    "Ticker": ticker,
                    "Shares": share,
                    "Average Cost": avg_cost,
                    "Current Price": current_price,
                    "Cost Basis": cost_basis,
                    "Market Value": market_value,
                    "Profit/Loss": profit_loss,
                    "Total Return %": total_return
                })

        if len(portfolio_rows) == 0:
            st.error("None of your tickers returned valid data.")
            st.stop()

        portfolio = pd.DataFrame(portfolio_rows)

        total_cost = portfolio["Cost Basis"].sum()
        total_value = portfolio["Market Value"].sum()
        total_profit = total_value - total_cost
        total_return_pct = (total_profit / total_cost) * 100 if total_cost != 0 else 0

        portfolio["Allocation %"] = (portfolio["Market Value"] / total_value) * 100

        selected_tickers = portfolio["Ticker"].tolist()

        st.subheader("Portfolio Summary")

        col1, col2, col3, col4 = st.columns(4)

        col1.metric("Total Market Value", format_money(total_value))
        col2.metric("Total Cost Basis", format_money(total_cost))
        col3.metric("Profit/Loss", format_money(total_profit))
        col4.metric("Total Return", format_percent(total_return_pct))

        st.subheader("Current Positions")

        display_portfolio = portfolio.copy()

        money_columns = [
            "Average Cost",
            "Current Price",
            "Cost Basis",
            "Market Value",
            "Profit/Loss"
        ]

        for column in money_columns:
            display_portfolio[column] = display_portfolio[column].map(format_money)

        display_portfolio["Total Return %"] = display_portfolio["Total Return %"].map(format_percent)
        display_portfolio["Allocation %"] = display_portfolio["Allocation %"].map(format_percent)

        st.dataframe(display_portfolio, use_container_width=True)

        st.download_button(
            label="Download Portfolio CSV",
            data=portfolio.to_csv(index=False),
            file_name="portfolio_analysis.csv",
            mime="text/csv"
        )

        st.subheader("Portfolio Allocation")

        allocation_chart = px.pie(
            portfolio,
            names="Ticker",
            values="Market Value",
            title="Allocation by Stock"
        )

        st.plotly_chart(allocation_chart, use_container_width=True)

        st.subheader("Market Value by Position")

        bar_chart = px.bar(
            portfolio,
            x="Ticker",
            y="Market Value",
            title="Market Value by Stock",
            text="Market Value"
        )

        bar_chart.update_traces(
            texttemplate="$%{text:,.2f}",
            textposition="outside"
        )

        st.plotly_chart(bar_chart, use_container_width=True)

        st.subheader("Portfolio Value Over Time")

        shares_map = portfolio.set_index("Ticker")["Shares"]

        portfolio_value_history = close_prices[selected_tickers].multiply(
            shares_map,
            axis=1
        ).sum(axis=1)

        value_chart = px.line(
            portfolio_value_history,
            x=portfolio_value_history.index,
            y=portfolio_value_history.values,
            title="Portfolio Value History",
            labels={
                "x": "Date",
                "y": "Portfolio Value ($)"
            }
        )

        st.plotly_chart(value_chart, use_container_width=True)

        st.subheader("Portfolio Growth vs S&P 500")

        benchmark_data = yf.download(
            "SPY",
            period=period,
            auto_adjust=True,
            progress=False
        )

        if benchmark_data.empty:
            st.warning("Could not load S&P 500 benchmark data.")
        else:
            sp500_prices = get_close_prices(benchmark_data, ["SPY"])

            if sp500_prices.empty:
                st.warning("Could not find S&P 500 closing price data.")
            else:
                spy_series = sp500_prices.iloc[:, 0]

                comparison_df = pd.DataFrame({
                    "Your Portfolio": portfolio_value_history,
                    "S&P 500": spy_series
                })

                comparison_df = comparison_df.dropna()

                if comparison_df.empty:
                    st.warning("Not enough data to compare your portfolio with the S&P 500.")
                else:
                    portfolio_start_value = comparison_df["Your Portfolio"].iloc[0]
                    portfolio_current_value = comparison_df["Your Portfolio"].iloc[-1]
                    portfolio_dollar_change = portfolio_current_value - portfolio_start_value

                    spy_start_price = comparison_df["S&P 500"].iloc[0]
                    spy_current_price = comparison_df["S&P 500"].iloc[-1]
                    spy_dollar_change = spy_current_price - spy_start_price

                    portfolio_growth_pct = (
                        portfolio_current_value / portfolio_start_value - 1
                    ) * 100

                    spy_growth_pct = (
                        spy_current_price / spy_start_price - 1
                    ) * 100

                    growth_difference = portfolio_growth_pct - spy_growth_pct

                    st.write("### Percentage Summary")

                    percent_col1, percent_col2, percent_col3 = st.columns(3)

                    percent_col1.metric(
                        "Your Portfolio Growth",
                        format_percent(portfolio_growth_pct)
                    )

                    percent_col2.metric(
                        "S&P 500 Growth",
                        format_percent(spy_growth_pct)
                    )

                    percent_col3.metric(
                        "Growth Difference",
                        format_percent(growth_difference)
                    )

                    st.write("### Dollar Summary")

                    dollar_col1, dollar_col2, dollar_col3 = st.columns(3)

                    dollar_col1.metric(
                        "Your Portfolio $ Change",
                        format_money(portfolio_dollar_change)
                    )

                    dollar_col2.metric(
                        "S&P 500/SPY $ Change",
                        format_money(spy_dollar_change)
                    )

                    dollar_col3.metric(
                        "Your Current Portfolio Value",
                        format_money(portfolio_current_value)
                    )

                    percent_chart_df = pd.DataFrame(index=comparison_df.index)

                    percent_chart_df["Your Portfolio Growth %"] = (
                        comparison_df["Your Portfolio"] / portfolio_start_value - 1
                    ) * 100

                    percent_chart_df["S&P 500 Growth %"] = (
                        comparison_df["S&P 500"] / spy_start_price - 1
                    ) * 100

                    dollar_chart_df = pd.DataFrame(index=comparison_df.index)

                    dollar_chart_df["Your Portfolio Value"] = comparison_df["Your Portfolio"]
                    dollar_chart_df["S&P 500 / SPY Price"] = comparison_df["S&P 500"]

                    for ticker in selected_tickers:
                        stock_series = close_prices[ticker].reindex(comparison_df.index).ffill()

                        if stock_series.empty:
                            continue

                        shares_owned = portfolio.loc[
                            portfolio["Ticker"] == ticker,
                            "Shares"
                        ].iloc[0]

                        stock_start_price = stock_series.iloc[0]

                        percent_chart_df[f"{ticker} Growth %"] = (
                            stock_series / stock_start_price - 1
                        ) * 100

                        dollar_chart_df[f"{ticker} Position Value"] = stock_series * shares_owned

                    st.write("### Percentage Growth Chart")

                    percent_growth_chart = px.line(
                        percent_chart_df,
                        x=percent_chart_df.index,
                        y=percent_chart_df.columns,
                        title="Percentage Growth: Portfolio, Individual Stocks, and S&P 500",
                        labels={
                            "value": "Growth (%)",
                            "index": "Date",
                            "variable": "Investment"
                        }
                    )

                    st.plotly_chart(percent_growth_chart, use_container_width=True)

                    st.write("### Dollar Amount Chart")

                    dollar_value_chart = px.line(
                        dollar_chart_df,
                        x=dollar_chart_df.index,
                        y=dollar_chart_df.columns,
                        title="Dollar Amount: Portfolio, Individual Stock Positions, and S&P 500",
                        labels={
                            "value": "Dollar Amount ($)",
                            "index": "Date",
                            "variable": "Investment"
                        }
                    )

                    st.plotly_chart(dollar_value_chart, use_container_width=True)

                    comparison_rows = []

                    comparison_rows.append({
                        "Investment": "Your Portfolio",
                        "Starting Amount": portfolio_start_value,
                        "Current Amount": portfolio_current_value,
                        "Dollar Change": portfolio_dollar_change,
                        "Growth %": portfolio_growth_pct
                    })

                    comparison_rows.append({
                        "Investment": "S&P 500 / SPY",
                        "Starting Amount": spy_start_price,
                        "Current Amount": spy_current_price,
                        "Dollar Change": spy_dollar_change,
                        "Growth %": spy_growth_pct
                    })

                    for ticker in selected_tickers:
                        stock_series = close_prices[ticker].reindex(comparison_df.index).ffill()

                        if stock_series.empty:
                            continue

                        starting_price = stock_series.iloc[0]
                        current_price = stock_series.iloc[-1]

                        shares_owned = portfolio.loc[
                            portfolio["Ticker"] == ticker,
                            "Shares"
                        ].iloc[0]

                        stock_start_value = starting_price * shares_owned
                        stock_current_value = current_price * shares_owned
                        stock_dollar_change = stock_current_value - stock_start_value

                        stock_growth_pct = (
                            current_price / starting_price - 1
                        ) * 100

                        comparison_rows.append({
                            "Investment": ticker,
                            "Starting Amount": stock_start_value,
                            "Current Amount": stock_current_value,
                            "Dollar Change": stock_dollar_change,
                            "Growth %": stock_growth_pct
                        })

                    comparison_table = pd.DataFrame(comparison_rows)

                    st.write("### Dollar Change Table")

                    display_comparison = comparison_table.copy()

                    dollar_columns = [
                        "Starting Amount",
                        "Current Amount",
                        "Dollar Change"
                    ]

                    for column in dollar_columns:
                        display_comparison[column] = display_comparison[column].map(format_money)

                    display_comparison["Growth %"] = display_comparison["Growth %"].map(format_percent)

                    st.dataframe(display_comparison, use_container_width=True)

                    st.write("### Dollar Change Chart")

                    dollar_change_chart = px.bar(
                        comparison_table,
                        x="Investment",
                        y="Dollar Change",
                        title="Dollar Change by Investment",
                        text="Dollar Change"
                    )

                    dollar_change_chart.update_traces(
                        texttemplate="$%{text:,.2f}",
                        textposition="outside"
                    )

                    st.plotly_chart(dollar_change_chart, use_container_width=True)

                    if growth_difference > 0:
                        st.success(
                            f"Your portfolio outperformed the S&P 500 by {format_percent(growth_difference)} "
                            f"over this time period."
                        )
                    elif growth_difference < 0:
                        st.error(
                            f"Your portfolio underperformed the S&P 500 by {format_percent(abs(growth_difference))} "
                            f"over this time period."
                        )
                    else:
                        st.info("Your portfolio performed the same as the S&P 500 over this time period.")

        st.subheader("Stock Price History")

        price_chart = px.line(
            close_prices[selected_tickers],
            title="Stock Price History"
        )

        st.plotly_chart(price_chart, use_container_width=True)

        st.caption(
            "Data comes from Yahoo Finance through yfinance. "
            "This project is for educational purposes only and is not financial advice."
        )

    except Exception as error:
        st.error("Something went wrong.")
        st.write(error)

else:
    st.info("Enter your portfolio on the left, then click Analyze Portfolio.")
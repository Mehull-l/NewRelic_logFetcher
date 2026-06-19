import requests
from datetime import datetime

from log_fetcher.config.settings import (
    NEW_RELIC_USER_KEY,
    NEW_RELIC_ACCOUNT_ID
)

def is_iso_timestamp(value):

    try:
        datetime.fromisoformat(value)
        return True

    except ValueError:
        return False
def fetch_logs(
    service_name,
    start_time,
    end_time,
    trace_id=None
):

    nrql_query = (
        f"SELECT * FROM Log "
        f"WHERE service = '{service_name}' "
    )

    if (
        is_iso_timestamp(start_time)
        and
        is_iso_timestamp(end_time)
    ):

        start_time_nrql = (
            start_time.replace(
                "T",
                " "
            )
        )

        end_time_nrql = (
            end_time.replace(
                "T",
                " "
            )
        )

        nrql_query += (
            f"SINCE '{start_time_nrql}' "
            f"UNTIL '{end_time_nrql}' "
        )

    else:

        nrql_query += (
            f"SINCE {start_time} "
            f"UNTIL {end_time} "
        )

   

    url = "https://api.newrelic.com/graphql"

    headers = {
        "Content-Type": "application/json",
        "API-Key": NEW_RELIC_USER_KEY
    }

    graphql_query = {
        "query": f"""
        {{
          actor {{
            account(id: {NEW_RELIC_ACCOUNT_ID}) {{
              nrql(query: "{nrql_query}") {{
                results
              }}
            }}
          }}
        }}
        """
    }
    print(nrql_query)
    response = requests.post(
        url,
        headers=headers,
        json=graphql_query
    )

    return response.json()
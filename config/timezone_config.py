"""
Timezone Configuration
West Coast Martial Arts Academy - San Diego, CA
"""

from pytz import timezone
from datetime import datetime

# ============================================================================
# CLIENT LOCATION
# ============================================================================
CLIENT_NAME = "West Coast Martial Arts Academy"
CLIENT_ADDRESS = "10890 Thornmint Road, Suite B, San Diego, CA 92127"
CLIENT_CITY = "San Diego"
CLIENT_STATE = "CA"
CLIENT_COUNTRY = "USA"

# ============================================================================
# TIMEZONE CONFIGURATION
# ============================================================================
# San Diego is in Pacific Time Zone
CLIENT_TIMEZONE = 'US/Pacific'  # PST/PDT (UTC-8/UTC-7)

# Get timezone object
TIMEZONE = timezone(CLIENT_TIMEZONE)

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def get_client_time():
    """Get current time in client's timezone (San Diego)"""
    return datetime.now(TIMEZONE)

def get_client_date():
    """Get current date in client's timezone (San Diego)"""
    return get_client_time().date()

def get_today_range():
    """
    Get today's date range in client's timezone (San Diego)
    Returns: (from_date, to_date) - both timezone-aware datetime objects
    """
    client_now = get_client_time()
    from_date = client_now.replace(hour=0, minute=0, second=0, microsecond=0)
    to_date = client_now.replace(hour=23, minute=59, second=59, microsecond=999999)
    return from_date, to_date

def convert_utc_to_client(utc_datetime):
    """
    Convert UTC datetime to client's timezone (San Diego)
    
    Args:
        utc_datetime: datetime object in UTC
    
    Returns:
        datetime object in client's timezone
    """
    if utc_datetime.tzinfo is None:
        # Assume UTC if no timezone info
        from pytz import utc
        utc_datetime = utc.localize(utc_datetime)
    return utc_datetime.astimezone(TIMEZONE)

def format_client_time(dt, format_str='%I:%M %p'):
    """
    Format datetime in client's timezone
    
    Args:
        dt: datetime object
        format_str: strftime format string
    
    Returns:
        formatted string
    """
    if dt.tzinfo is None:
        # Assume UTC if no timezone info
        from pytz import utc
        dt = utc.localize(dt)
    client_dt = dt.astimezone(TIMEZONE)
    return client_dt.strftime(format_str)

def get_timezone_info():
    """Get timezone information for display"""
    client_now = get_client_time()
    return {
        'timezone': CLIENT_TIMEZONE,
        'current_time': client_now.strftime('%Y-%m-%d %I:%M:%S %p %Z'),
        'utc_offset': client_now.strftime('%z'),
        'is_dst': bool(client_now.dst()),
        'timezone_name': client_now.tzname()
    }

# ============================================================================
# TIMEZONE INFO
# ============================================================================
"""
Pacific Time Zone (San Diego, CA):
- Standard Time (PST): UTC-8 (November - March)
- Daylight Time (PDT): UTC-7 (March - November)

Daylight Saving Time:
- Starts: Second Sunday in March at 2:00 AM (spring forward)
- Ends: First Sunday in November at 2:00 AM (fall back)

Current Status:
- October 16, 2025 is in PDT (Daylight Saving Time)
- UTC Offset: -7 hours
"""

if __name__ == "__main__":
    # Display timezone information
    print("="*70)
    print(f"  {CLIENT_NAME}")
    print("="*70)
    print(f"\nLocation: {CLIENT_ADDRESS}")
    print(f"City: {CLIENT_CITY}, {CLIENT_STATE}")
    print(f"\nTimezone: {CLIENT_TIMEZONE}")
    
    info = get_timezone_info()
    print(f"\nCurrent Time (San Diego): {info['current_time']}")
    print(f"UTC Offset: {info['utc_offset']}")
    print(f"Daylight Saving: {'Yes (PDT)' if info['is_dst'] else 'No (PST)'}")
    print(f"Timezone Name: {info['timezone_name']}")
    
    print(f"\nLocal Time (Your Computer): {datetime.now().strftime('%Y-%m-%d %I:%M:%S %p')}")
    
    from_date, to_date = get_today_range()
    print(f"\nToday's Range (San Diego):")
    print(f"  From: {from_date.strftime('%Y-%m-%d %I:%M:%S %p %Z')}")
    print(f"  To:   {to_date.strftime('%Y-%m-%d %I:%M:%S %p %Z')}")
    
    print("\n" + "="*70)

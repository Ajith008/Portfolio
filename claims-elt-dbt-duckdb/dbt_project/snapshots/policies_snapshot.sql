{% snapshot policies_snapshot %}
{{ config(
    target_schema='snapshots',
    unique_key='policy_id',
    strategy='timestamp',
    updated_at='updated_at'
) }}
select * from {{ ref('stg_policies') }}
{% endsnapshot %}
